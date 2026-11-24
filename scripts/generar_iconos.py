"""Genera todos los íconos de ChambaTex desde un solo dibujo: «C cosida» (C con costura punteada + aguja ámbar).
Percy eligió la opción B el 19-11-2026 (antes: 3 puntadas + punto ámbar, del 17-11)."""
import pathlib
from PIL import Image
from playwright.sync_api import sync_playwright
IC = pathlib.Path(r"D:\proyectos\chambatex\static\icons")
AZUL, AMBAR, BLANCO = "#2E3D8F", "#F0B34A", "#FFFFFF"
# Council 19-11-2026: puntadas sueltas en círculo = ícono de «cargando». Ahora la C es un trazo continuo (una cinta)
# con la costura marcada encima, y la aguja ámbar. En 16 px va sin costura (si no, es una mancha).
_C = "M22.5 9.6A9 9 0 1 0 22.5 22.4"
_AGUJA = (f'<path d="M20 23.6 27 16.6" stroke="{AMBAR}" stroke-width="2.6" stroke-linecap="round"/>'
          f'<circle cx="26" cy="17.6" r="1" fill="{AZUL}"/>')
GLIFO = (f'<path d="{_C}" fill="none" stroke="{BLANCO}" stroke-width="4.6" stroke-linecap="round"/>'
         f'<path d="{_C}" fill="none" stroke="{AZUL}" stroke-width="1" stroke-linecap="round" stroke-dasharray="1.5 1.7"/>' + _AGUJA)
GLIFO_16 = (f'<path d="{_C}" fill="none" stroke="{BLANCO}" stroke-width="5" stroke-linecap="round"/>'
            f'<path d="M19.5 24 27.5 16" stroke="{AMBAR}" stroke-width="3.4" stroke-linecap="round"/>')
def redondo(glifo=None):
    # nombre histórico: ahora es un cuadrado redondeado (rx 9), igual que el logo de la cabecera
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32"><rect width="32" height="32" rx="9" fill="{AZUL}"/>{glifo or GLIFO}</svg>'
def cuadrado(escala):
    # fondo a sangre; el glifo (que ocupa ~6..26 de 32) se escala desde el centro
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32"><rect width="32" height="32" fill="{AZUL}"/>'
            f'<g transform="translate(16 16) scale({escala}) translate(-16 -16)">{GLIFO}</g></svg>')
(IC / "chambatex.svg").write_text(redondo() + "\n", encoding="utf-8")
salidas = [("favicon-32.png", redondo(), 32), ("favicon-16.png", redondo(GLIFO_16), 16), ("apple-touch-icon.png", cuadrado(.82), 180),
           ("icon-192.png", cuadrado(.82), 192), ("icon-512.png", cuadrado(.82), 512), ("icon-maskable-512.png", cuadrado(.62), 512)]
og = f'''<html><head><link href="https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,800&family=Instrument+Sans:wght@600;700&display=swap" rel="stylesheet">
<style>body{{margin:0;width:1200px;height:630px;background:#F6F4EF;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:18px;font-family:"Instrument Sans",sans-serif;color:#1B1E29;border-bottom:10px solid {AMBAR};box-sizing:border-box}}
.marca{{display:flex;flex-direction:column;align-items:center;gap:14px;font:800 96px/1 "Bricolage Grotesque",sans-serif;letter-spacing:-.03em}}
.marca svg{{width:110px;height:110px}} h2{{margin:0;font:800 42px/1.1 "Bricolage Grotesque";color:{AZUL};text-align:center}}
.pills{{display:flex;gap:14px}} .pills span{{background:#fff;border:2px solid #D5D2C8;border-radius:999px;padding:12px 26px;font-weight:700;font-size:30px}}
.gratis{{background:{AZUL}!important;color:#fff;border-color:{AZUL}!important}}</style></head>
<body><div class="marca">{redondo()}ChambaTex</div><h2>Chamba, talleres<br>y servicios textiles</h2>
<div class="pills"><span>Gamarra y Lima</span><span class="gratis">Gratis</span></div></body></html>'''
with sync_playwright() as p:
    b = p.chromium.launch()
    for nombre, svg, lado in salidas:
        pg = b.new_page(viewport={"width": lado, "height": lado})
        pg.set_content(f'<html><body style="margin:0;background:transparent">{svg.replace("<svg ", f"<svg width={lado} height={lado} ", 1)}</body></html>')
        pg.screenshot(path=str(IC / nombre), omit_background=True, clip={"x": 0, "y": 0, "width": lado, "height": lado})
        pg.close()
    pg = b.new_page(viewport={"width": 1200, "height": 630}); pg.set_content(og); pg.wait_for_timeout(1500)
    pg.screenshot(path=str(IC / "og-chambatex.png")); b.close()
ico = Image.open(IC / "favicon-32.png")
ico.save(r"D:\proyectos\chambatex\static\favicon.ico", sizes=[(16, 16), (32, 32)], append_images=[Image.open(IC / "favicon-16.png")])
(IC / "favicon-16.png").unlink()
print("ok")
