"""Genera todos los íconos de ChambaTex desde un solo dibujo (3 puntadas gruesas + punto ámbar)."""
import pathlib
from PIL import Image
from playwright.sync_api import sync_playwright
IC = pathlib.Path(r"D:\proyectos\chambatex\static\icons")
AZUL, AMBAR, BLANCO = "#2E3D8F", "#F0B34A", "#FFFFFF"
GLIFO = (f'<path d="M6.5 19.5 9.5 15.5M13.5 16.5 17 21.5M21 21.5 25.5 17.5" fill="none" stroke="{BLANCO}" '
         f'stroke-width="3.6" stroke-linecap="round"/><circle cx="16" cy="9" r="3.2" fill="{AMBAR}"/>')
def redondo():
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32"><circle cx="16" cy="16" r="16" fill="{AZUL}"/>{GLIFO}</svg>'
def cuadrado(escala):
    # fondo a sangre; el glifo (que ocupa ~6..26 de 32) se escala desde el centro
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32"><rect width="32" height="32" fill="{AZUL}"/>'
            f'<g transform="translate(16 16) scale({escala}) translate(-16 -16)">{GLIFO}</g></svg>')
(IC / "chambatex.svg").write_text(redondo() + "\n", encoding="utf-8")
salidas = [("favicon-32.png", redondo(), 32), ("favicon-16.png", redondo(), 16), ("apple-touch-icon.png", cuadrado(.82), 180),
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
