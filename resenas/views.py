from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from cuentas.dispositivo import cuentas_recordadas
from cuentas.verificacion import celular_verificado, pedir_verificacion
from directorio.models import TIPO_RUTA, Perfil
from sitio.limites import excede_usuario

from . import servicios
from .models import Reporte, Resena

ESTRELLAS = [(i, str(i)) for i in range(1, 6)]


class ResenaForm(forms.Form):
    relacion = forms.ChoiceField(label="¿Cómo trabajaron?")
    p1 = forms.TypedChoiceField(choices=ESTRELLAS, coerce=int, widget=forms.RadioSelect)
    p2 = forms.TypedChoiceField(choices=ESTRELLAS, coerce=int, widget=forms.RadioSelect)
    p3 = forms.TypedChoiceField(choices=ESTRELLAS, coerce=int, widget=forms.RadioSelect)
    p4 = forms.TypedChoiceField(choices=ESTRELLAS, coerce=int, widget=forms.RadioSelect)
    texto = forms.CharField(label="Cuéntale a los demás", min_length=30, max_length=1200, widget=forms.Textarea(
        attrs={"rows": 4, "placeholder": "¿Pagan puntual? ¿Cumplen la fecha? ¿Cómo es el trato?"}))

    def __init__(self, *args, perfil, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["relacion"].choices = [(r, r) for r in Resena.RELACIONES[perfil.tipo]]
        for i, nombre in enumerate(perfil.dimensiones, 1):
            self.fields[f"p{i}"].label = nombre
            self.fields[f"p{i}"].error_messages["required"] = f"Elige de 1 a 5 estrellas en «{nombre}»."
        self.fields["texto"].error_messages["min_length"] = "Escribe al menos 30 letras para que la reseña ayude a otros."


@login_required
def escribir(request, ruta, slug):
    perfil = get_object_or_404(Perfil.objects.publicos(), slug=slug, tipo=TIPO_RUTA.get(ruta))
    dispositivo_ids = cuentas_recordadas(request)
    motivo = servicios.puede_resenar(request.user, perfil, dispositivo_ids)
    if motivo:
        if not celular_verificado(request.user):
            return pedir_verificacion(request, motivo)
        messages.warning(request, motivo)
        return redirect(perfil)
    previa = Resena.objects.filter(perfil=perfil, autor=request.user).first()
    inicial = previa and {"relacion": previa.relacion, "p1": previa.p1, "p2": previa.p2, "p3": previa.p3, "p4": previa.p4, "texto": previa.texto} or {}
    relacion = request.GET.get("relacion") or ""
    if not inicial.get("relacion") and relacion in Resena.RELACIONES[perfil.tipo]:
        inicial["relacion"] = relacion
    form = ResenaForm(request.POST or None, perfil=perfil, initial=inicial or None)
    if request.method == "POST" and form.is_valid():
        if excede_usuario(request.user, "resena", 3, 86400):
            form.add_error(None, "Llegaste al máximo de reseñas por hoy. Vuelve mañana.")
        else:
            d = form.cleaned_data
            resena, nueva = servicios.guardar(perfil, request.user, d["relacion"], [d["p1"], d["p2"], d["p3"], d["p4"]],
                                              d["texto"], dispositivo_ids)
            texto = ("Tu reseña ya se ve con «Trato en ChambaTex»." if resena.con_trato
                     else "Tu reseña ya se ve en la ficha." if nueva else "Actualizamos tu reseña.")
            messages.success(request, texto,
                             extra_tags=f"deshacer:/resenas/{resena.pk}/deshacer/" if nueva else "")
            return redirect(perfil.get_absolute_url() + "#resenas")
    return render(request, "resenas/escribir.html", {"perfil": perfil, "form": form, "previa": previa})


@login_required
@require_POST
def deshacer(request, pk):
    resena = get_object_or_404(Resena, pk=pk, autor=request.user)
    perfil = resena.perfil
    if resena.se_puede_deshacer:
        servicios.borrar(resena)
        messages.info(request, "Quitamos tu reseña.")
    else:
        messages.warning(request, "Pasaron más de 15 minutos. Puedes editarla desde la ficha.")
    return redirect(perfil.get_absolute_url() + "#resenas")


@login_required
@require_POST
def responder(request, pk):
    resena = get_object_or_404(Resena, pk=pk, perfil__dueno=request.user)
    texto = (request.POST.get("respuesta") or "").strip()[:800]
    resena.respuesta, resena.respuesta_en = texto, timezone.now() if texto else None
    resena.save(update_fields=["respuesta", "respuesta_en"])
    messages.success(request, "Respuesta publicada." if texto else "Respuesta quitada.")
    return redirect(resena.perfil.get_absolute_url() + f"#r{resena.pk}")


@login_required
@require_POST
def reportar(request, pk):
    resena = get_object_or_404(Resena.objects.publicadas(), pk=pk)
    motivo = request.POST.get("motivo")
    if motivo not in dict(Reporte.MOTIVOS):
        messages.warning(request, "Elige un motivo para reportar.")
    else:
        servicios.reportar(resena, request.user, motivo, request.POST.get("detalle", ""))
        messages.success(request, "Gracias. Revisaremos la reseña.")
    return redirect(resena.perfil.get_absolute_url() + "#resenas")
