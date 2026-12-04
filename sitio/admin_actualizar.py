"""Percy 24-11-2026: página «Actualizar leads» del admin.

- Estado de la PC que trae los leads del buscador de Hipertex (latido cada 10 min) y de las últimas cargas.
- Botón «Actualizar ahora»: deja un pedido que la PC toma en su próxima vuelta.
- «Cargar un lead a mano»: crea la ficha o el aviso sin pasar por la PC (sirve desde el celular).
"""
from datetime import timedelta

from django import forms
from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied
from django.http import JsonResponse
from django.shortcuts import redirect
from django.template.response import TemplateResponse
from django.urls import reverse
from django.utils import timezone

from directorio import carga_manual
from directorio.models import Rubro, Zona

from .models import Actualizacion, Configuracion, texto_frecuencia

FOTO_MAX = 4 * 1024 * 1024  # Vercel no deja pasar más de ~4.5 MB por pedido
PERMISO = "sitio.change_configuracion"


class LeadForm(forms.Form):
    tipo = forms.ChoiceField(label="¿Qué es?", choices=carga_manual.TIPOS, widget=forms.RadioSelect, initial="taller")
    texto = forms.CharField(label="Texto del anuncio", widget=forms.Textarea(attrs={"rows": 6}), required=False,
                            help_text="Pégalo tal cual. Los celulares, correos, enlaces y nombres se tapan solos.")
    zona = forms.ModelChoiceField(label="Zona", queryset=Zona.objects.filter(activo=True), empty_label="Elige la zona")
    rubros = forms.ModelMultipleChoiceField(label="Qué vende (solo si es venta)", queryset=Rubro.objects.filter(activo=True),
                                            required=False, widget=forms.CheckboxSelectMultiple)
    whatsapp = forms.CharField(label="WhatsApp del anuncio (opcional)", max_length=15, required=False,
                               help_text="9 dígitos. No se muestra: sirve para el botón «Escribir por WhatsApp» y para "
                                         "que el dueño reclame su ficha.",
                               widget=forms.TextInput(attrs={"inputmode": "numeric", "autocomplete": "off"}))
    enlace = forms.URLField(label="Enlace de la publicación (opcional)", required=False, assume_scheme="https",
                            help_text="Solo posts públicos de Facebook o videos de TikTok.")
    foto = forms.ImageField(label="Foto del anuncio (opcional)", required=False, help_text="Hasta 4 MB.")
    foto_revisada = forms.BooleanField(label="Revisé la foto: no se ven celulares, nombres ni caras (si es maquinista, tampoco la suya)", required=False)

    def clean(self):
        d = super().clean()
        foto = d.get("foto")
        if foto and foto.size > FOTO_MAX:
            self.add_error("foto", "La foto pesa más de 4 MB: mándala por WhatsApp a ti mismo y súbela de nuevo (se achica).")
        if foto and not d.get("foto_revisada"):
            self.add_error("foto_revisada", "Marca esta casilla: la foto se publica tal cual.")
        if not d.get("texto", "").strip() and not foto:
            self.add_error("texto", "Pega el texto del anuncio o sube su foto.")
        if d.get("tipo") == "tienda" and not d.get("rubros"):
            self.add_error("rubros", "Marca qué vende (máquinas, telas…).")
        return d


def estado_pc(conf):
    latido = conf.pc_latido
    if latido is None:
        return "nunca", "La PC todavía no se conectó. Revisa que la tarea «ChambaTex - actualizar leads» esté creada."
    minutos = int((timezone.now() - latido).total_seconds() // 60)
    if minutos <= 20:
        return "ok", f"La PC está prendida (respondió hace {minutos} min)."
    return "apagada", (f"La PC no responde desde el {timezone.localtime(latido):%d/%m a las %H:%M}. Mientras esté apagada "
                       "no entran leads del buscador; la carga a mano sí funciona.")


def actualizar(request):
    if not request.user.has_perm(PERMISO):
        raise PermissionDenied
    form = LeadForm()
    conf = Configuracion.objects.filter(pk=1).first() or Configuracion()
    estado, texto_pc = estado_pc(conf)
    if request.method == "POST" and request.POST.get("accion") == "actualizar":
        pendiente = Actualizacion.objects.filter(estado__in=[Actualizacion.Estado.PEDIDA, Actualizacion.Estado.CORRIENDO]).first()
        if pendiente:
            messages.info(request, "Ya hay una actualización en camino: no hace falta pedir otra.")
        else:
            Actualizacion.objects.create(pedida_por=request.user, origen=Actualizacion.Origen.BOTON)
            if estado == "ok":
                messages.success(request, "Listo: la PC la toma en unos 5 minutos. Recarga esta página para ver cómo va.")
            else:
                messages.warning(request, "Quedó pedida, pero la PC no responde: se hará cuando la prendas.")
        return redirect("sitio_actualizar")
    if request.method == "POST" and request.POST.get("accion") == "cancelar":
        n = Actualizacion.objects.filter(estado=Actualizacion.Estado.PEDIDA).update(
            estado=Actualizacion.Estado.ERROR, fin=timezone.now(), resumen="Cancelada desde el admin")
        messages.info(request, "Pedido cancelado." if n else "Ese pedido ya lo estaba haciendo la PC: no se puede cancelar.")
        return redirect("sitio_actualizar")
    if request.method == "POST" and request.POST.get("accion") == "lead":
        form = LeadForm(request.POST, request.FILES)
        if form.is_valid():
            d = form.cleaned_data
            try:
                perfil, aviso, nuevo = carga_manual.cargar(tipo=d["tipo"], texto=d["texto"], zona=d["zona"],
                                                           whatsapp=d["whatsapp"], enlace=d["enlace"] or "",
                                                           foto=d["foto"], rubros=d["rubros"])
            except carga_manual.CargaError as e:
                form.add_error(None, str(e))
            else:
                que = "Aviso publicado" if aviso else ("Ficha creada" if nuevo else "Publicación sumada a su ficha")
                messages.success(request, f"{que}: «{aviso.titulo if aviso else perfil.nombre}». Ábrela para revisarla.")
                request.session["ultimo_lead"] = {"ver": aviso and reverse("avisos:lista") or perfil.get_absolute_url(),
                                                  "editar": reverse("admin:directorio_perfil_change", args=[perfil.pk])}
                return redirect(reverse("sitio_actualizar") + "#cargar")
    ultimas = list(Actualizacion.objects.select_related("pedida_por")[:10])
    ok = next((a for a in ultimas if a.estado == Actualizacion.Estado.OK), None)
    return TemplateResponse(request, "admin/sitio/actualizacion.html", {
        **admin.site.each_context(request),
        "title": "Actualizar leads", "frecuencia": texto_frecuencia(conf.actualizar_cada_min),
        "pausado": not conf.actualizar_cada_min, "estado_pc": estado, "texto_pc": texto_pc, "ultimas": ultimas, "ultima_ok": ok,
        "en_camino": next((a for a in ultimas if a.estado in (Actualizacion.Estado.PEDIDA, Actualizacion.Estado.CORRIENDO)), None),
        "atrasada": not ok or timezone.now() - (ok.fin or ok.pedida) > timedelta(hours=6),
        "form": form, "ultimo_lead": request.session.pop("ultimo_lead", None),
        "url_progreso": reverse("sitio_actualizar_progreso"),
    })


def progreso(request):
    if not request.user.has_perm(PERMISO):
        raise PermissionDenied
    act = Actualizacion.objects.filter(
        estado__in=[Actualizacion.Estado.PEDIDA, Actualizacion.Estado.CORRIENDO]).order_by("-pk").first()
    respuesta = JsonResponse({"hay": False} if act is None else {
        "hay": True,
        "id": act.pk,
        "estado": act.estado,
        "estado_texto": act.get_estado_display(),
        "porcentaje": act.progreso if act.estado == Actualizacion.Estado.CORRIENDO else 0,
        "etapa": ("Esperando a la PC" if act.estado == Actualizacion.Estado.PEDIDA
                  else act.etapa or "Preparando la PC"),
    })
    respuesta["Cache-Control"] = "no-store"
    return respuesta
