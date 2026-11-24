from datetime import timedelta

from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from directorio.models import Zona
from sitio.embudo import corte, pide_cuenta
from sitio.limites import excede

from . import servicios
from .models import Aviso, Pago, Plan


class AvisoForm(forms.ModelForm):
    class Meta:
        model = Aviso
        fields = ["tipo", "titulo", "detalle", "pago", "zona"]
        labels = {"tipo": "Tipo de aviso", "titulo": "Título", "detalle": "Detalle", "zona": "Zona"}
        widgets = {"titulo": forms.TextInput(attrs={"placeholder": "Ej.: Se necesita remalladora para polos"}),
                   "detalle": forms.Textarea(attrs={"rows": 4, "placeholder": "Qué prenda, horario, cuánto tiempo…"}),
                   "pago": forms.TextInput(attrs={"placeholder": "Ej.: S/ 0.35 por prenda"}),
                   "tipo": forms.RadioSelect}

    def __init__(self, *args, rol, **kwargs):
        super().__init__(*args, **kwargs)
        permitidos = Aviso.TIPOS_POR_ROL.get(rol, [Aviso.Tipo.TALLER])
        self.fields["tipo"].choices = [(t.value, t.label) for t in permitidos]
        self.fields["zona"].queryset = Zona.objects.filter(activo=True)
        self.fields["zona"].required = True
        self.fields["zona"].empty_label = "Elige el distrito"


class PagoForm(forms.ModelForm):
    class Meta:
        model = Pago
        fields = ["metodo", "captura", "numero_operacion"]
        labels = {"metodo": "Pagaste con", "captura": "Captura del pago", "numero_operacion": "Número de operación"}
        widgets = {"metodo": forms.RadioSelect, "captura": forms.ClearableFileInput(attrs={"accept": "image/*"}),
                   "numero_operacion": forms.TextInput(attrs={"inputmode": "numeric"})}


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
    if pide_cuenta(request):  # embudo: «ver más» pide cuenta gratis
        return corte(request, titulo="Avisos", total=avisos.count(), por_pagina=20, que="avisos")
    pagina = Paginator(avisos, 20).get_page(request.GET.get("pagina"))
    cupo = servicios.cupo(request.user) if request.user.is_authenticated else None
    return render(request, "avisos/lista.html", {"pagina": pagina, "tipos": Aviso.Tipo.choices, "tipo": tipo, "cupo": cupo,
                                                 "oferta": _oferta(request) if request.GET.get("mios") else None})


def _oferta(request):
    """Embudo (docs/PLAN_EMBUDO.md): en «Mis avisos», ofrecer el plan en el momento justo, sin tapar nada.
    «nuevo»: acaba de publicar su aviso gratis. «vencido»: se le venció y no tiene otro activo."""
    u = request.user
    if not u.is_authenticated or servicios.suscripciones_vigentes(u).exists():  # con plan o en la prueba: nada
        return None
    mios = Aviso.objects.filter(autor=u).exclude(estado=Aviso.Estado.OCULTO)
    if request.GET.get("nuevo") and mios.filter(suscripcion__isnull=True).order_by("-creado").first():
        return "nuevo"
    if not Aviso.vigentes().filter(autor=u).exists() and mios.filter(vence__lte=timezone.now()).exists():
        return "vencido"
    return None


@login_required
def nuevo(request):
    cupo = servicios.cupo(request.user)
    if not cupo.puede:
        messages.info(request, cupo.texto + " Elige un plan para seguir publicando.")
        return redirect("avisos:planes")
    form = AvisoForm(request.POST or None, rol=request.user.rol)
    if request.method == "POST" and form.is_valid():
        if excede(f"aviso:{request.user.id}", 20, 3600):
            form.add_error(None, "Publicaste muchos avisos seguidos. Espera un momento.")
        else:
            try:
                servicios.publicar(request.user, perfil=request.user.perfiles.first(), **form.cleaned_data)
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
        aviso.estado = Aviso.Estado.ACTIVO
        messages.success(request, "Aviso visible otra vez.")
    aviso.save(update_fields=["estado"])
    return redirect("/avisos/?mios=1")


def planes(request):
    pendiente = request.user.is_authenticated and Pago.objects.filter(usuario=request.user, estado=Pago.Estado.PENDIENTE).select_related("plan").first()
    activos = list(servicios.suscripciones_vigentes(request.user)) if request.user.is_authenticated else []
    cupo = servicios.cupo(request.user) if request.user.is_authenticated else None
    # embudo: quien todavía no usó su prueba gratis ve que puede probar el plan completo
    from sitio.models import Configuracion
    dias = Configuracion.actual().dias_prueba
    puede_probar = bool(dias and servicios.plan_prueba()) and not activos and (
        not request.user.is_authenticated or (request.user.tiene_ficha_propia and not servicios.prueba(request.user)))
    return render(request, "avisos/planes.html", {"planes": Plan.objects.filter(activo=True), "pendiente": pendiente,
                                                  "activos": activos, "cupo": cupo,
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
