"""Genera perfil, portada y láminas de la página de Facebook de ChambaTex (PNG). Uso: python generar.py"""
from pathlib import Path
from playwright.sync_api import sync_playwright

AQUI = Path(__file__).resolve().parent
EST = AQUI.parents[1] / "static"
F = (EST / "vendor/fuentes").as_uri()
P = (EST / "vendor/phosphor/phosphor.css").as_uri()

MARCA = '''<path d="M22.5 9.6A9 9 0 1 0 22.5 22.4" fill="none" stroke="#fff" stroke-width="4.6" stroke-linecap="round"/>
<path d="M22.5 9.6A9 9 0 1 0 22.5 22.4" fill="none" stroke="#2E3D8F" stroke-width="1" stroke-linecap="round" stroke-dasharray="1.5 1.7"/>
<path d="M20 23.6 27 16.6" stroke="#F0B34A" stroke-width="2.6" stroke-linecap="round"/><circle cx="26" cy="17.6" r="1" fill="#2E3D8F"/>'''
LOGO = f'<svg viewBox="0 0 32 32"><rect width="32" height="32" rx="9" fill="#2E3D8F"/>{MARCA}</svg>'

CSS = f'''@font-face{{font-family:B;src:url({F}/bricolage.woff2);font-weight:200 800}}
@font-face{{font-family:I;src:url({F}/instrument.woff2);font-weight:400 700}}
*{{box-sizing:border-box;margin:0}} body{{font-family:I;color:#1B1E29;overflow:hidden}} h1{{font-family:B;font-weight:800;letter-spacing:-.025em;line-height:1.02}}
.lam{{width:1080px;height:1350px;background:#2E3D8F;padding:64px;display:flex;flex-direction:column}}
.tag{{flex:1;background:#F6F4EF;border-radius:28px;padding:64px 64px 56px;position:relative;display:flex;flex-direction:column}}
.tag:before{{content:"";position:absolute;inset:18px;border:4px dashed #F0B34A;border-radius:18px}}
.cab{{display:flex;align-items:center;gap:20px;font:800 46px B;letter-spacing:-.02em}} .cab svg{{width:76px}}
.para{{margin-top:76px;font:600 38px I;color:#2E3D8F}}
.lam h1{{font-size:112px;margin-top:16px;text-wrap:balance}}
ul{{list-style:none;padding:0;margin-top:auto;border-top:3px solid #D5CFBF}}
li{{display:flex;align-items:center;gap:28px;font:600 42px/1.2 I;padding:25px 0;border-bottom:3px solid #D5CFBF}} li i{{font-size:56px;color:#2E3D8F}}
.pie{{margin-top:42px;background:#2E3D8F;color:#fff;border-radius:18px;padding:27px 34px;font:700 43px I;text-align:center}}
.port{{width:1640px;height:624px;background:#2E3D8F;color:#fff;text-align:center;position:relative}}
.port h1{{font-size:104px;padding-top:112px}} .port p{{font:600 42px I;margin-top:30px}} .port .w{{display:inline-block;margin-top:38px;background:#F0B34A;color:#1B1E29;font:700 40px I;padding:16px 36px;border-radius:16px}}
.port svg{{position:absolute;inset:0;width:100%;height:100%}} .port div{{position:relative}}'''

LAMINAS = {
 "2_clientes": ("Para clientes y marcas", "¿Buscas taller para tu pedido?",
   [("magnifying-glass", "Busca talleres por prenda y zona"), ("storefront", "Publica tu pedido gratis"), ("handshake", "Trata directo, sin comisión")], "www.chambatex.pe/talleres"),
 "3_talleres": ("Para talleres", "¿Tu taller necesita pedidos?",
   [("factory", "Crea tu ficha gratis"), ("t-shirt", "Mira qué piden los clientes"), ("user-plus", "Publica si buscas personal")], "www.chambatex.pe"),
 "4_maquinistas": ("Para maquinistas y ayudantes", "¿Buscas chamba en costura?",
   [("needle", "Recta, remalle y habilitado"), ("briefcase", "Talleres que buscan personal"), ("hand-waving", "Escríbeles directo, gratis")], "www.chambatex.pe/avisos"),
 "5_maquinas": ("Para comprar y vender", "¿Vendes o buscas máquinas?",
   [("gear", "Rectas, remalladoras y más"), ("magnifying-glass", "Compara avisos en un solo lugar"), ("check-circle", "Publica la tuya gratis, con foto")], "www.chambatex.pe/maquinas"),
}

def doc(cuerpo):
    return f'<!doctype html><html lang="es"><meta charset="utf-8"><link rel="stylesheet" href="{P}"><style>{CSS}</style><body>{cuerpo}'

def paginas():
    yield "perfil", 1080, 1080, f'<div style="width:1080px;height:1080px;background:#2E3D8F;display:grid;place-items:center"><svg width="980" viewBox="1.5 0 32 32">{MARCA}</svg></div>'
    yield "portada", 1640, 624, '''<div class="port"><svg viewBox="0 0 1640 624" fill="none" stroke="#F0B34A" stroke-width="5" stroke-linecap="round" stroke-dasharray="22 16"><path d="M0 46H1640M0 578H1640"/></svg>
<div><h1>La chamba textil<br>del Perú, al toque</h1><p>Talleres, maquinistas, servicios y máquinas</p><span class="w">www.chambatex.pe</span></div></div>'''
    for n, (para, t, items, url) in LAMINAS.items():
        li = "".join(f'<li><i class="ph ph-{i}"></i>{x}</li>' for i, x in items)
        yield n, 1080, 1350, f'<div class="lam"><div class="tag"><div class="cab">{LOGO}ChambaTex</div><p class="para">{para}</p><h1>{t}</h1><ul>{li}</ul><div class="pie">{url}</div></div></div>'

with sync_playwright() as p:
    nav = p.chromium.launch()
    for nombre, w, h, cuerpo in paginas():
        tmp = AQUI / "_tmp.html"; tmp.write_text(doc(cuerpo), encoding="utf-8")
        pg = nav.new_page(viewport={"width": w, "height": h}); pg.goto(tmp.as_uri()); pg.evaluate("document.fonts.ready"); pg.wait_for_timeout(300)
        desb = pg.evaluate("[...document.querySelectorAll('h1,li,p,.pie')].filter(e=>e.scrollWidth>e.clientWidth+1).length")
        pg.screenshot(path=str(AQUI / f"{nombre}.png")); print(nombre, "desborda:", desb); pg.close()
    nav.close(); tmp.unlink()
