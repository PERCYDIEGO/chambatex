"""Embudo (Percy 24-11-2026, docs/PLAN_EMBUDO.md): sin cuenta se ve la 1ª página de cada lista y cualquier ficha;
«ver más» (página 2 en adelante) pide crear la cuenta gratis. Las fichas siguen abiertas: Google entra por sitemap.xml.
No se detecta a Google por user-agent (eso sería cloaking)."""
import re
from urllib.parse import parse_qs, urlencode, urlsplit

from django.shortcuts import redirect, render

LISTAS = re.compile(r"^/(talleres|maquinistas|proveedores|tiendas|avisos|comunidad)/$")


def _numero(valor) -> int:
    """Página pedida; lo que no sea un entero positivo cuenta como la 1."""
    valor = str(valor or "")
    return int(valor) if valor.isdigit() and int(valor) > 0 else 1


def pide_cuenta(request) -> bool:
    """Anónimo pidiendo la página 2 o más de una lista."""
    return not request.user.is_authenticated and _numero(request.GET.get("pagina")) > 1


def es_lista(sig: str) -> bool:
    """¿El `next` es «ver más» de una lista? (para volver directo ahí tras crear la cuenta)."""
    partes = urlsplit(sig)
    return bool(LISTAS.match(partes.path)) and _numero((parse_qs(partes.query).get("pagina") or [""])[0]) > 1


def _primera(sig: str) -> str:
    partes = urlsplit(sig)
    resto = {k: v for k, v in parse_qs(partes.query).items() if k != "pagina"}
    return f"{partes.path}?{urlencode(resto, doseq=True)}" if resto else partes.path


def corte(request, *, titulo: str, total: int, por_pagina: int, que: str, form=None):
    """Pantalla «te faltan N talleres: crea tu cuenta». `que`: «talleres», «avisos»… en minúscula.
    Si no hay más resultados que los de la 1ª página, no se promete «ver más»: vuelve a la 1ª (council QA)."""
    sig = request.get_full_path()
    if total is not None and total <= por_pagina:
        return redirect(_primera(sig))
    from cuentas.forms import RegistroForm
    return render(request, "sitio/corte_cuenta.html", {
        "titulo": titulo, "total": total, "mostrados": por_pagina, "que": que,
        "restantes": None if total is None else total - por_pagina,
        "next": sig, "primera": _primera(sig), "form": form or RegistroForm(),
    })


def corte_con_errores(request, form, sig: str):
    """El formulario del corte tuvo un error (celular ya usado, sin aceptar…): se vuelve a mostrar el mismo corte,
    sin perder el «ver más» (council UX/QA 24-11-2026)."""
    return render(request, "sitio/corte_cuenta.html", {
        "titulo": "Crea tu cuenta", "total": None, "restantes": None, "que": "resultados",
        "next": sig, "primera": _primera(sig), "form": form,
    })
