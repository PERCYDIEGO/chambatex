"""Council móvil 18-11-2026 (a11y/rendimiento): fuentes e íconos propios, caché de 7 días con versión."""
import hashlib
import re
import shutil
from pathlib import Path

R = Path(__file__).resolve().parents[1]


def sub(nombre, a, b):
    p = R / nombre
    bak = p.with_name(p.name + ".bak.20261118")
    if not bak.exists():
        shutil.copy2(p, bak)
    s = p.read_text(encoding="utf-8")
    assert a in s, (nombre, a[:80])
    p.write_text(s.replace(a, b, 1), encoding="utf-8")


def v(ruta):  # versión corta según el contenido del archivo
    return hashlib.md5((R / ruta).read_bytes()).hexdigest()[:8]


# fuentes propias (antes Google Fonts: 107 KB y otro dominio que bloquea el dibujo)
fuentes = f"""@font-face{{font-family:"Instrument Sans";src:url("instrument.woff2?v={v('static/vendor/fuentes/instrument.woff2')}") format("woff2");font-weight:400 700;font-style:normal;font-display:swap}}
@font-face{{font-family:"Bricolage Grotesque";src:url("bricolage.woff2?v={v('static/vendor/fuentes/bricolage.woff2')}") format("woff2");font-weight:700 800;font-style:normal;font-display:swap}}
"""
(R / "static/vendor/fuentes/fuentes.css").write_text(
    "/* Instrument Sans y Bricolage Grotesque (OFL), recortadas a latín/español. */\n" + fuentes, encoding="utf-8")

# los woff2 de íconos también con versión
ico = R / "static/vendor/phosphor/phosphor.css"
s = ico.read_text(encoding="utf-8")
s = re.sub(r'url\("(Phosphor(?:-Fill)?\.woff2)(?:\?v=[0-9a-f]+)?"\)',
           lambda m: f'url("{m.group(1)}?v={v("static/vendor/phosphor/" + m.group(1))}")', s)
ico.write_text(s, encoding="utf-8")

sub("templates/base.html", '''<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,700;12..96,800&family=Instrument+Sans:wght@400;500;600;700&display=swap" rel="stylesheet">
<script src="https://unpkg.com/@phosphor-icons/web@2.1.1" defer></script>
<link rel="stylesheet" href="{% static 'css/chambatex.css' %}">''', '''{# Council móvil 18-11-2026: fuentes e íconos propios y recortados (antes ~450 KB de Google y unpkg; ahora ~90 KB) #}
<link rel="preload" href="{% static 'vendor/fuentes/instrument.woff2' %}?v={{ static_v.fuente }}" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="{% static 'vendor/phosphor/Phosphor.woff2' %}?v={{ static_v.iconos }}" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{% static 'vendor/fuentes/fuentes.css' %}?v={{ static_v.css }}">
<link rel="stylesheet" href="{% static 'vendor/phosphor/phosphor.css' %}?v={{ static_v.css }}">
<link rel="stylesheet" href="{% static 'css/chambatex.css' %}?v={{ static_v.css }}">''')
sub("templates/base.html", '''<script src="{% static 'js/chambatex.js' %}" defer></script>''',
    '''<script src="{% static 'js/chambatex.js' %}?v={{ static_v.css }}" defer></script>''')

sub("sitio/context.py", '''def sitio(request):
    return {"sitio": Configuracion.actual(), "modo_prueba": settings.MODO_PRUEBA}''', '''def _versiones():
    """?v= de los estáticos: cambia cuando cambia el archivo, así el celular los guarda 7 días sin quedar viejo."""
    import hashlib
    base = settings.BASE_DIR / "static"

    def h(*rutas):
        m = hashlib.md5()
        for r in rutas:
            try:
                m.update((base / r).read_bytes())
            except OSError:
                pass
        return m.hexdigest()[:8]
    return {"css": h("css/chambatex.css", "js/chambatex.js", "vendor/fuentes/fuentes.css", "vendor/phosphor/phosphor.css"),
            "fuente": h("vendor/fuentes/instrument.woff2"), "iconos": h("vendor/phosphor/Phosphor.woff2")}


_VERSIONES = None


def sitio(request):
    global _VERSIONES
    if _VERSIONES is None or settings.DEBUG:
        _VERSIONES = _versiones()
    return {"sitio": Configuracion.actual(), "modo_prueba": settings.MODO_PRUEBA, "static_v": _VERSIONES}''')

sub("config/settings.py", '''    WHITENOISE_MAX_AGE = 60 * 60''',
    '''    WHITENOISE_MAX_AGE = 7 * 24 * 60 * 60  # los enlaces llevan ?v= con el contenido (sitio/context.py)''')
print("ok")
