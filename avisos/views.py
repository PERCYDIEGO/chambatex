import re
from datetime import timedelta

from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import F, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from directorio.models import Zona
from sitio.embudo import corte, pide_cuenta
from sitio.limites import excede_usuario, sin_limite

from . import servicios
from cuentas.verificacion import celular_verificado, pedir_verificacion
from .models import Aviso, Pago, Plan

RE_CELULAR = re.compile(r"(?:\+?\s?51[\s.,\-/()]*)?(?:\d[\s.,\-/()]{0,2}){6,}\d")
RE_CELULAR_CORTO = re.compile(r"(?:(?i:cel\w*|whats?app\w*|wsp|llam\w*|escrib\w* al|al)\s*:?\s*)9[\d\s.\-]{4,}\d|\b9\d{2}[\s.\-]?\d{2,3}\s*$")

ORDENES_AVISOS = [("recientes", "Más recientes"), ("calificacion", "Mejor calificados"), ("resenas", "Más reseñas")]
CRITERIOS_AVISOS = {
    "recientes": ("-creado",),
    "calificacion": (F("perfil__puntaje_orden").desc(nulls_last=True), "-creado"),
    "resenas": (F("perfil__num_resenas").desc(nulls_last=True), "-creado"),
}


class AvisoForm(forms.ModelForm):
    class Meta:
        model = Aviso
        fields = ["tipo", "titulo", "zona", "detalle", "pago"]
        labels = {"tipo": "¿Qué necesitas?", "titulo": "Título del aviso", "zona": "¿Dónde?",
                  "detalle": "Cuéntanos un poco más", "pago": "Remuneración"}
        help_texts = {
            "tipo": "Ya marcamos la opción según tu cuenta.",
            "titulo": "Una línea: qué necesitas y, si aplica, para qué prenda.",
            "zona": "El distrito donde se hará el trabajo.",
            "detalle": "Experiencia, modalidad (destajo o jornal) u horario. Sin celulares.",
            "pago": "Solo si quieres indicarla; puedes dejarlo vacío.",
        }
        widgets = {"titulo": forms.TextInput(attrs={"placeholder": "Ej.: Busco personal destajero o jornalero para polos"}),
                   "detalle": forms.Textarea(attrs={"rows": 4,
                                                    "placeholder": "Ej.: Personal con experiencia en confección de polos. "
                                                                   "Destajo o jornal, horario a coordinar."}),
                   "pago": forms.TextInput(attrs={"placeholder": "Ej.: S/ 35 por día"}),
                   "tipo": forms.RadioSelect}

    def __init__(self, *args, rol=None, perfil=None, **kwargs):
        super().__init__(*args, **kwargs)
        clave = perfil.tipo if perfil and perfil.tipo else rol
        permitidos = Aviso.TIPOS_POR_FICHA.get(clave, [Aviso.Tipo.TALLER])
        self.fields["tipo"].choices = [(t.value, t.label) for t in permitidos]
        self.fields["tipo"].initial = permitidos[0].value
        if len(permitidos) > 1:
            self.fields["tipo"].help_text = f"Ya marcamos «{permitidos[0].label}»; puedes cambiarla."
        else:
            self.fields["tipo"].help_text = "Ya está marcada según tu cuenta."
        self.fields["zona"].queryset = Zona.objects.filter(activo=True)
        self.fields["zona"].required = True
        self.fields["zona"].empty_label = "Elige el distrito"
        if perfil and perfil.zona_id:
            self.fields["zona"].initial = perfil.zona_id

    def clean_titulo(self):
        return self._sin_celular("titulo", self.cleaned_data["titulo"])

    def clean_detalle(self):
        return self._sin_celular("detalle", self.cleaned_data["detalle"])

    def _sin_celular(self, campo, valor):
        if RE_CELULAR.search(valor) or RE_CELULAR_CORTO.search(valor):
            raise forms.ValidationError("Quita el celular del texto; usa «Responder» para que te escriban.", code="celular")
        return valor


class PagoForm(forms.ModelForm):
    numero_operacion = forms.CharField(
        label="Número de operación", required=True, max_length=30,
        help_text="Cópialo de la captura; si no sale, escríbenos por WhatsApp con la captura.",
        widget=forms.TextInput(attrs={"inputmode": "numeric"}),
    )

    class Meta:
        model = Pago
        fields = ["metodo", "captura", "numero_operacion"]
        labels = {"metodo": "Pagaste con", "captura": "Captura del pago", "numero_operacion": "Número de operación"}
        widgets = {"metodo": forms.RadioSelect, "captura": forms.ClearableFileInput(attrs={"accept": "image/*"})}


def lista(request):
    if request.GET.get("mios") and not request.user.is_authenticated:
        return redirect(f"/cuenta/entrar/?next={request.get_full_path()}")
    avisos = Aviso.vigentes().select_related("perfil", "zona", "autor")
    tipo = request.GET.get("tipo")
    if tipo in Aviso.Tipo.values:
        avisos = avisos.filter(tipo=tipo)
    if request.GET.get("mios") and request.user.is_authenticated:
        avisos = (Aviso.objects.filter(Q(autor=request.user) | Q(autor__isnull=True, perfil__dueno=request.user))  # + los importados de su ficha
                  .exclude(estado=Aviso.Estado.OCULTO).select_related("perfil", "zona"))
    orden = request.GET.get("orden")
    if orden not in CRITERIOS_AVISOS:
        orden = "recientes"
    avisos = avisos.order_by(*CRITERIOS_AVISOS[orden])
    if pide_cuenta(request):  # embudo: «ver más» pide cuenta gratis
        return corte(request, titulo="Avisos", total=avisos.count(), por_pagina=20, que="avisos")
    pagina = Paginator(avisos, 20).get_page(request.GET.get("pagina"))
    cupo = servicios.cupo(request.user) if request.user.is_authenticated else None
    pedidos = contexto_pedidos(request, "lista") if tipo == Aviso.Tipo.TALLER and not request.GET.get("mios") else {}
    return render(request, "avisos/lista.html", {**pedidos, "pagina": pagina, "tipos": Aviso.Tipo.choices, "tipo": tipo, "cupo": cupo,
                                                 "ordenes": ORDENES_AVISOS, "orden": orden,
                                                 "oferta": _oferta(request) if request.GET.get("mios") else None})


def contexto_pedidos(request, modo):
    """Pedidos de clientes vistos en grupos (Percy 25-11-2026, «los 3») para includes/pedidos_vistos.html.
    Con cuenta: ver su publicación y escribirle por WhatsApp (máx. PedidoVisto.MAX_TALLERES talleres)."""
    from django.db.models import Count, Exists, OuterRef

    from .models import PedidoContacto, PedidoVisto
    u = request.user
    pedidos = []
    if modo == "lista":
        qs = PedidoVisto.recientes().exclude(whatsapp="", enlace="").annotate(n_contactos=Count("contactos"))
        if u.is_authenticated:
            qs = qs.annotate(ya_escribi=Exists(PedidoContacto.objects.filter(pedido=OuterRef("pk"), usuario=u)))
        pedidos = list(qs[:40])
        limite_sin_respuesta = timezone.now() - timedelta(hours=servicios.HORAS_SIN_RESPUESTA)
        for p in pedidos:
            p.libres = max(0, PedidoVisto.MAX_TALLERES - p.n_contactos)
            p.sin_respuesta = not p.n_contactos and p.publicado <= limite_sin_respuesta
    rol = getattr(u, "rol", "") if u.is_authenticated else ""
    acceso = servicios.acceso_pedidos(u, request)  # Ilimitado: todos; paquete/prueba: 3 por semana; sin plan: 1
    return {"resumen": PedidoVisto.resumen(), "modo": modo, "pedidos": pedidos, "max_talleres": PedidoVisto.MAX_TALLERES,
            "acceso": acceso, "gratis_semana": servicios.PEDIDOS_GRATIS_SEMANA,
            "es_taller": rol in ("taller", "proveedor"), "es_maquinista": rol == "maquinista", "es_visitante": not u.is_authenticated,
            "es_equipo": u.is_authenticated and u.is_staff}


def _oferta(request):
    """Embudo (docs/PLAN_EMBUDO.md): en «Mis avisos», ofrecer el plan en el momento justo, sin tapar nada.
    «nuevo»: acaba de publicar su aviso gratis. «vencido»: se le venció y no tiene otro activo."""
    u = request.user
    if not u.is_authenticated or sin_limite(u) or servicios.suscripciones_vigentes(u).exists():  # con plan o en la prueba: nada
        return None
    mios = Aviso.objects.filter(autor=u).exclude(estado=Aviso.Estado.OCULTO)
    if request.GET.get("nuevo") and mios.filter(suscripcion__isnull=True).order_by("-creado").first():
        return "nuevo"
    if not Aviso.vigentes().filter(autor=u).exists() and mios.filter(vence__lte=timezone.now()).exists():
        return "vencido"
    return None


@login_required
def nuevo(request):
    if not celular_verificado(request.user):
        return pedir_verificacion(request, "Confirma tu celular para publicar avisos.")
    cupo = servicios.cupo(request.user)
    if not cupo.puede:
        messages.info(request, cupo.texto + " Elige un plan para seguir publicando.")
        return redirect("avisos:planes")
    perfil = request.user.perfiles.first() if request.user.tiene_ficha_propia else None
    form = AvisoForm(request.POST or None, rol=request.user.rol, perfil=perfil)
    pedido = request.GET.get("tipo", "")  # 25-11-2026: «Tengo un taller y busco personal» llega con ?tipo=personal
    if request.method == "GET" and pedido in {v for v, _ in form.fields["tipo"].choices}:
        form.fields["tipo"].initial = pedido
    if request.method == "POST" and form.is_valid():
        if excede_usuario(request.user, "aviso", 20, 3600):
            form.add_error(None, "Publicaste muchos avisos seguidos. Espera un momento.")
        else:
            try:
                servicios.publicar(request.user, perfil=perfil, **form.cleaned_data)
            except PermissionError as e:
                messages.warning(request, str(e))
                return redirect("avisos:planes")
            messages.success(request, "Tu aviso ya está publicado.")
            return redirect("/avisos/?mios=1&nuevo=1")
    return render(request, "avisos/nuevo.html", {"form": form, "cupo": cupo})


@login_required
@require_POST
def pausar(request, pk):
    aviso = get_object_or_404(Aviso.objects.filter(Q(autor=request.user) | Q(autor__isnull=True, perfil__dueno=request.user)), pk=pk)
    if aviso.estado == Aviso.Estado.ACTIVO:
        aviso.estado = Aviso.Estado.PAUSADO
        messages.success(request, "Aviso pausado. Ya no se muestra.", extra_tags=f"deshacer:/avisos/{aviso.pk}/pausar/")
    elif aviso.estado == Aviso.Estado.PAUSADO:
        permiso = servicios.puede_reactivar(request.user, aviso)  # no se salta el cupo gratis
        if not permiso.puede:
            messages.warning(request, permiso.texto)
            return redirect("/avisos/?mios=1")
        aviso.estado = Aviso.Estado.ACTIVO
        messages.success(request, "Aviso visible otra vez.")
    aviso.save(update_fields=["estado"])
    return redirect("/avisos/?mios=1")


def planes(request):
    pendiente = request.user.is_authenticated and Pago.objects.filter(usuario=request.user, estado=Pago.Estado.PENDIENTE).select_related("plan").order_by("-creado").first()
    rechazado = request.user.is_authenticated and Pago.objects.filter(usuario=request.user, estado=Pago.Estado.RECHAZADO).select_related("plan").order_by("-creado").first()
    activos = list(servicios.suscripciones_vigentes(request.user)) if request.user.is_authenticated else []
    cupo = servicios.cupo(request.user) if request.user.is_authenticated else None
    # embudo: quien todavía no usó su prueba gratis ve que puede probar el plan completo
    from sitio.models import Configuracion
    dias = Configuracion.actual().dias_prueba
    puede_probar = bool(dias and servicios.plan_prueba()) and not activos and (
        not request.user.is_authenticated or (request.user.tiene_ficha_propia and not servicios.prueba(request.user)
                                              and not servicios.prueba_usada_en_dispositivo(request, request.user)))
    return render(request, "avisos/planes.html", {"planes": Plan.objects.filter(activo=True), "pendiente": pendiente,
                                                   "rechazado": rechazado, "activos": activos, "cupo": cupo,
                                                   "dias_prueba": dias if puede_probar else 0, "plan_prueba": servicios.plan_prueba()})


@login_required
def pagar(request, codigo):
    plan = get_object_or_404(Plan, codigo=codigo, activo=True, precio__gt=0)
    form = PagoForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        if Pago.objects.filter(usuario=request.user, estado=Pago.Estado.PENDIENTE).count() >= 3:
            form.add_error(None, "Ya tienes 3 pagos por revisar. Espera a que los activemos.")
        else:
            pago = form.save(commit=False)
            pago.usuario, pago.plan, pago.monto = request.user, plan, plan.precio
            try:
                pago.save()
            except forms.ValidationError as e:
                form.add_error("captura", e)
            else:
                return redirect("avisos:pago_recibido", pk=pago.pk)
    return render(request, "avisos/pagar.html", {"plan": plan, "form": form})


@login_required
def pago_recibido(request, pk):
    pago = get_object_or_404(Pago.objects.select_related("plan"), pk=pk, usuario=request.user)
    from sitio.models import Configuracion
    limite = pago.creado + timedelta(hours=Configuracion.actual().horas_activacion)
    return render(request, "avisos/pago_recibido.html", {"pago": pago, "limite": limite})
