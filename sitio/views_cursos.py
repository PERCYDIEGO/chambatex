"""Sección /cursos/ (Percy 14-12-2026): temario de cada curso y «Avísame cuando abra». Aún no hay clases ni cobro."""
from django.contrib import messages
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from directorio.models import Perfil

from .forms import InteresCursoForm, PreferenciaClaseForm
from .limites import excede, excede_usuario, ip
from .models import Curso, InteresCurso
from .politica import POLITICA_VERSION
from .turnstile import verificar as verificar_turnstile

_SESION = "cursos_avisame"  # {slug: {"fin": últimos 3 dígitos, "id": la fila, solo si la creó este navegador}}


def _abierto(request) -> bool:
    """Solo el administrador ve los cursos completos; el público los ve con candado (Percy 14-12-2026)."""
    u = request.user
    return bool(u.is_authenticated and u.is_superuser)


def lista(request):
    cursos = list(Curso.objects.filter(activo=True).select_related("requisito"))
    return render(request, "cursos/lista.html", {
        "abierto": _abierto(request),
        "cursos": [c for c in cursos if not c.presencial], "presenciales": [c for c in cursos if c.presencial],
        "hay_quien_ensena": Perfil.objects.registrados().filter(servicios__slug="cursos-de-costura").exists()})


def _bloques(texto):
    """Texto de la lección gratis → bloques [{"t": h|p|ul|ol, "x": …}] (la plantilla escapa: nada de HTML crudo)."""
    bloques, lista, tipo = [], [], ""
    for linea in (texto or "").splitlines():
        linea = linea.strip()
        if not linea:
            continue
        nuevo, item = "", ""
        if linea.startswith("- "):
            nuevo, item = "ul", linea[2:]
        elif linea[:1].isdigit() and linea[1:3] == ". ":
            nuevo, item = "ol", linea[3:]
        if nuevo:
            if lista and tipo != nuevo:
                bloques.append({"t": tipo, "x": lista})
                lista = []
            tipo = nuevo
            lista.append(item)
            continue
        if lista:
            bloques.append({"t": tipo, "x": lista})
            lista, tipo = [], ""
        bloques.append({"t": "h", "x": linea[3:]} if linea.startswith("## ") else {"t": "p", "x": linea})
    if lista:
        bloques.append({"t": tipo, "x": lista})
    return bloques


def muestra(request, slug):
    curso = get_object_or_404(Curso, slug=slug, activo=True)
    if not curso.muestra.strip():
        return redirect(curso.get_absolute_url())
    return render(request, "cursos/muestra.html", {"curso": curso, "bloques": _bloques(curso.muestra), "abierto": _abierto(request)})


def _recordar(request, slug, dato=None):
    anotados = dict(request.session.get(_SESION) or {})
    anotados.pop(slug, None)
    if dato:
        anotados[slug] = dato
    request.session[_SESION] = anotados


def _suyos(curso, usuario):
    """Pedidos que esta cuenta puede ver y quitar. Crear cuenta no prueba que el celular sea suyo: por número, solo
    si está verificado (council 14-12-2026)."""
    mios = Q(usuario=usuario)
    if usuario.celular_verificado:
        mios |= Q(celular=usuario.celular)
    return InteresCurso.objects.filter(mios, curso=curso)


def _texto_prefiere(p):
    """«sábado · Gamarra», para repetir lo que eligió."""
    dia = dict(InteresCurso.HORARIOS).get(p.get("horario"), "")
    return " · ".join(x for x in (dia, p["zona"].nombre if p.get("zona") else "") if x)


def _anotar(request, curso, celular, usuario=None):
    prefiere = PreferenciaClaseForm(request.POST).elegidas() if curso.presencial and not curso.fecha else {}
    InteresCurso.limpiar()
    interes, nuevo = InteresCurso.objects.get_or_create(
        curso=curso, celular=celular, defaults={"usuario": usuario, "politica_version": POLITICA_VERSION, **prefiere})
    if not nuevo and interes.avisado:  # ya se le avisó de una fecha anterior: vuelve a la lista de pendientes
        InteresCurso.objects.filter(pk=interes.pk).update(
            avisado=None, creado=timezone.now(), politica_version=POLITICA_VERSION, **prefiere)
    if not nuevo and usuario and interes.usuario_id == usuario.pk and any(prefiere.values()):
        InteresCurso.objects.filter(pk=interes.pk).update(**prefiere)
        nuevo = True
    # nunca decimos si el número ya estaba; y quien no creó la fila no la puede borrar
    _recordar(request, curso.slug, {"fin": celular[-3:], "id": interes.pk if nuevo else None,
                                       "prefiere": _texto_prefiere(prefiere) if nuevo else ""})


def _quitar(request, curso, usuario=None):
    dato = (request.session.get(_SESION) or {}).get(curso.slug) or {}
    if dato.get("id"):
        InteresCurso.objects.filter(pk=dato["id"], curso=curso).delete()
    if usuario:
        _suyos(curso, usuario).delete()
    _recordar(request, curso.slug)


def detalle(request, slug):
    curso = get_object_or_404(Curso.objects.select_related("requisito"), slug=slug, activo=True)
    usuario = request.user if request.user.is_authenticated else None
    aqui = f"{curso.get_absolute_url()}#avisame"
    accion = request.POST.get("accion") if request.method == "POST" else ""
    if accion == "quitar":
        _quitar(request, curso, usuario)
        messages.success(request, "Quitamos el aviso que pediste desde aquí.")
        return redirect(aqui)
    if accion == "otro":  # otra persona usa el mismo celular o computadora
        _recordar(request, curso.slug)
        return redirect(aqui)

    form = InteresCursoForm(request.POST if request.method == "POST" and not usuario else None)
    error = ""
    if request.method == "POST":
        if usuario:
            if excede_usuario(usuario, "curso", 15, 3600):
                error = "Hiciste muchos pedidos seguidos. Intenta en una hora."
            else:
                _anotar(request, curso, usuario.celular, usuario)
                return redirect(aqui)
        elif form.is_valid():
            # tope alto: en redes móviles muchas personas salen por la misma IP
            if excede(f"curso:ip:{ip(request)}", 60, 3600):
                form.add_error(None, "Recibimos muchos pedidos desde esta conexión. Intenta en una hora.")
            elif not verificar_turnstile(request.POST.get("cf-turnstile-response"), ip(request), request.get_host()):
                form.add_error(None, "No pudimos comprobar que eres una persona. Vuelve a intentarlo.")
            else:
                _anotar(request, curso, form.cleaned_data["celular"])
                return redirect(aqui)

    anotado = (request.session.get(_SESION) or {}).get(curso.slug)
    suyo = _suyos(curso, usuario).select_related("zona").first() if usuario and not anotado else None
    if suyo:
        anotado = {"fin": usuario.celular[-3:], "prefiere": _texto_prefiere({"horario": suyo.horario, "zona": suyo.zona})}
    siguiente = curso.siguientes.filter(activo=True).first()
    abierto = _abierto(request)
    # Al público solo le llegan los títulos de los módulos: el detalle de las clases no sale en el HTML.
    modulos = curso.modulos if abierto else [{"titulo": m["titulo"], "dura": m.get("dura", ""), "clases": [], "n": len(m["clases"])}
                                             for m in curso.modulos]
    return render(request, "cursos/detalle.html", {
        "curso": curso, "form": form, "abierto": abierto, "modulos": modulos,
        "prefiere": PreferenciaClaseForm(request.POST or None) if curso.presencial and not curso.fecha else None,
        "requisito": curso.requisito if curso.requisito and curso.requisito.activo else None,
        "siguiente": siguiente, "anotado": anotado, "error_usuario": error,
        "otros": Curso.objects.filter(activo=True).exclude(pk__in=[curso.pk, siguiente.pk if siguiente else 0])})
