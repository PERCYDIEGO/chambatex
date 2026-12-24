from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Exists, F, OuterRef
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from chat.grupo import reflejar_post, reflejar_respuesta
from directorio.models import Prenda
from sitio.embudo import corte, pide_cuenta
from sitio.limites import excede_usuario

from .models import Post, Respuesta, Voto


class PostForm(forms.ModelForm):
    class Meta:
        model = Post
        fields = ["tipo", "titulo", "prenda", "cantidad", "cuerpo", "anonimo"]
        labels = {"tipo": "Tipo", "titulo": "Título", "cuerpo": "Detalle", "prenda": "Prenda", "cantidad": "Cantidad (unidades)"}
        widgets = {"cuerpo": forms.Textarea(attrs={"rows": 4, "placeholder": "Tela, tallas, si lleva estampado…"})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["prenda"].queryset = Prenda.objects.filter(activo=True)
        # Al cotizar, prenda y cantidad son obligatorias: que no digan «(opcional)» (prueba e2e 16-11-2026)
        tipo = (self.data.get("tipo") if self.is_bound else None) or self.initial.get("tipo")
        if tipo == Post.Tipo.COTIZACION:
            self.fields["prenda"].required = self.fields["cantidad"].required = True
            self.fields["prenda"].error_messages["required"] = "Elige la prenda que quieres cotizar."
            self.fields["cantidad"].error_messages["required"] = "Escribe cuántas unidades son."

    def clean(self):
        d = super().clean()
        if d.get("tipo") == Post.Tipo.COTIZACION:
            if not d.get("prenda"):
                self.add_error("prenda", "Elige la prenda que quieres cotizar.")
            if not d.get("cantidad"):
                self.add_error("cantidad", "Escribe cuántas unidades son.")
        return d


class RespuestaForm(forms.ModelForm):
    class Meta:
        model = Respuesta
        fields = ["texto", "precio_unitario"]
        labels = {"texto": "Tu respuesta"}
        widgets = {"texto": forms.Textarea(attrs={"rows": 3}), "precio_unitario": forms.NumberInput(attrs={"step": "0.01", "min": "0", "placeholder": "0.00"})}


ORDENES_COMUNIDAD = [("recientes", "Más recientes"), ("utiles", "Más útiles")]


def lista(request):
    posts = Post.objects.filter(estado=Post.Estado.PUBLICADO).select_related("autor", "prenda")
    tipo = request.GET.get("tipo")
    if tipo in Post.Tipo.values:
        posts = posts.filter(tipo=tipo)
    orden = request.GET.get("orden")
    if orden not in dict(ORDENES_COMUNIDAD):
        orden = "recientes"
    posts = posts.order_by("-votos", "-creado") if orden == "utiles" else posts.order_by("-creado")
    if request.user.is_authenticated:
        posts = posts.annotate(yo=Exists(Voto.objects.filter(post=OuterRef("pk"), usuario=request.user)))
    if pide_cuenta(request):  # embudo: «ver más» pide cuenta gratis
        return corte(request, titulo="Comunidad", total=posts.count(), por_pagina=20, que="preguntas y pedidos")
    pagina = Paginator(posts, 20).get_page(request.GET.get("pagina"))
    return render(request, "comunidad/lista.html", {"pagina": pagina, "tipos": Post.Tipo.choices, "tipo": tipo,
                                                    "ordenes": ORDENES_COMUNIDAD, "orden": orden})


def detalle(request, pk):
    post = get_object_or_404(Post.objects.select_related("autor", "prenda"), pk=pk, estado=Post.Estado.PUBLICADO)
    form = RespuestaForm(request.POST or None)
    if request.method == "POST":
        if not request.user.is_authenticated:
            return redirect(f"/cuenta/entrar/?next={request.path}")
        if form.is_valid():
            if excede_usuario(request.user, "resp", 30, 3600):
                form.add_error(None, "Respondiste muchas veces seguidas. Espera un momento.")
            else:
                with transaction.atomic():
                    r = form.save(commit=False)
                    r.post, r.autor = post, request.user
                    r.save()
                    Post.objects.filter(pk=post.pk).update(num_respuestas=F("num_respuestas") + 1)
                    reflejar_respuesta(r)
                messages.success(request, "Respuesta publicada.")
                return redirect(f"/comunidad/{post.pk}/#respuestas")
    respuestas = post.respuestas.filter(estado="publicado").select_related("autor")
    return render(request, "comunidad/detalle.html", {"post": post, "respuestas": respuestas, "form": form, "rango": post.precio_referencia()})


@login_required
def nuevo(request):
    tipo = request.GET.get("tipo") if request.GET.get("tipo") in Post.Tipo.values else Post.Tipo.PREGUNTA
    form = PostForm(request.POST or None, initial={"tipo": tipo, "anonimo": tipo == Post.Tipo.COTIZACION})
    if request.method == "POST" and form.is_valid():
        if excede_usuario(request.user, "post", 10, 3600):
            form.add_error(None, "Publicaste muchas veces seguidas. Espera un momento.")
        else:
            post = form.save(commit=False)
            post.autor = request.user
            with transaction.atomic():
                post.save()
                reflejar_post(post)
            messages.success(request, "Publicado. Te avisaremos cuando respondan.")
            return redirect("comunidad:detalle", pk=post.pk)
    return render(request, "comunidad/nuevo.html", {"form": form, "tipo": tipo})


@login_required
@require_POST
def votar(request, pk):
    post = get_object_or_404(Post, pk=pk, estado=Post.Estado.PUBLICADO)
    with transaction.atomic():
        _, creado = Voto.objects.get_or_create(post=post, usuario=request.user)
        if creado:
            Post.objects.filter(pk=pk).update(votos=F("votos") + 1)
        elif Voto.objects.filter(post=post, usuario=request.user).delete()[0]:
            Post.objects.filter(pk=pk, votos__gt=0).update(votos=F("votos") - 1)
    volver = request.POST.get("volver") or ""
    return redirect(volver if url_has_allowed_host_and_scheme(volver, {request.get_host()}) else "comunidad:lista")
