import base64,sys
sys.path.insert(0,"libs")
import cv2
for f in("v4_d.png","v4_d_osc.png","v5_d.png","v5_d_osc.png"):
    i=cv2.resize(cv2.imread(f),None,fx=3,fy=3,interpolation=cv2.INTER_CUBIC); print(f,cv2.QRCodeDetector().detectAndDecode(i)[0] or "NO LEE")
from playwright.sync_api import sync_playwright
B=lambda f:"data:image/png;base64,"+base64.b64encode(open(f,"rb").read()).decode()
N={1:("Tarjeta compacta","Una sola fila: ícono, Instalar y cerrar. En celular tapa la mitad que la de hoy."),2:("Franja bajo la cabecera","Parte de la web: empuja el contenido, no lo tapa."),
3:("Ficha con vista previa","Muestra la app y lo que gana la persona antes de instalar."),4:("Sección en la portada","Fija y con el estilo de mezclilla. En PC, QR para pasarla al celular."),
5:("Botón fijo + guía de pasos","No sale sola: se abre al tocar el botón. En iPhone enseña los 3 pasos.")}
with sync_playwright() as p:
    b=p.chromium.launch()
    for n,(t,d) in N.items():
        fs=[("Escritorio",f"v{n}_d.png",1440)]+([("Celular: el botón","v5_e.png",416),("Celular: la guía","v5_m.png",416)] if n==5 else [("Celular",f"v{n}_m.png",416)])
        g=b.new_page(viewport={"width":2000 if n<5 else 2450,"height":900})
        g.set_content(f'''<style>body{{margin:0;background:#E4E6EE;font-family:Segoe UI,sans-serif;color:#141A38;padding:36px 44px;width:max-content}}h1{{margin:0;font-size:54px}}p{{margin:4px 0 24px;font-size:32px}}.f{{display:flex;gap:36px;align-items:flex-start}}span{{display:block;font-size:26px;font-weight:600;margin-bottom:8px}}img{{display:block;border-radius:14px;box-shadow:0 8px 30px #0003}}</style><h1>Versión {n} · {t}</h1><p>{d}</p><div class=f>'''+"".join(f'<div><span>{a}</span><img src="{B(f)}" width={w}></div>' for a,f,w in fs)+"</div>")
        g.wait_for_timeout(200); g.locator("body").screenshot(path=f"lamina_{n}.png")
