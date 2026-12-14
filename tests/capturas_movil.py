"""Capturas y medidas en celular (360 px, Android típico) para el council de UX móvil.
    python tests\\capturas_movil.py [base]   (base por defecto http://127.0.0.1:8100)
Crea un usuario de prueba 955000161 y lo borra (con su ficha) al final."""
import re
import subprocess
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

B = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8100"
RAIZ = Path(__file__).resolve().parents[1]
OUT = RAIZ / "datos" / "capturas" / "movil"
OUT.mkdir(parents=True, exist_ok=True)
CEL = "955000161"

MEDIR = """() => {
  const vis = e => { const r = e.getBoundingClientRect(); const s = getComputedStyle(e);
    return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none'; };
  const chicos = [...document.querySelectorAll('a,button,input,select,textarea,summary,[role=button],label')]
    .filter(vis).filter(e => { const r = e.getBoundingClientRect();
      return (r.height < 44 || r.width < 44) && getComputedStyle(e).display !== 'inline' && !e.closest('p'); })
    .map(e => ((e.getAttribute('aria-label') || e.innerText || e.name || e.tagName) + '').trim().slice(0, 28) + ' ' +
      Math.round(e.getBoundingClientRect().width) + 'x' + Math.round(e.getBoundingClientRect().height));
  const letra = [...document.querySelectorAll('body *')].filter(e => e.childNodes.length && [...e.childNodes]
      .some(n => n.nodeType === 3 && n.textContent.trim())).filter(vis)
    .filter(e => parseFloat(getComputedStyle(e).fontSize) < 13).map(e => (e.innerText + '').trim().slice(0, 24));
  const h1 = document.querySelector('h1'); const r = h1 && h1.getBoundingClientRect();
  return {desborde: document.documentElement.scrollWidth > innerWidth, alto_pagina: document.documentElement.scrollHeight,
          botones_chicos: [...new Set(chicos)].slice(0, 10), n_chicos: chicos.length,
          letra_chica: [...new Set(letra)].slice(0, 6), n_letra_chica: letra.length,
          h1_y: r ? Math.round(r.top) : null};
}"""


def shell(codigo):
    return subprocess.run([str(RAIZ / ".venv/Scripts/python.exe"), "manage.py", "shell", "-c", codigo],
                          cwd=RAIZ, capture_output=True, text=True).stdout.strip()


def limpiar():
    return shell("from cuentas.models import Usuario;from directorio.models import Perfil;"
                 f"Perfil.objects.filter(dueno__celular='{CEL}').delete();"
                 f"print(Usuario.objects.filter(celular='{CEL}').delete())")


def foto(pg, nombre, tema):
    pg.wait_for_timeout(400)
    m = pg.evaluate(MEDIR)
    pg.screenshot(path=str(OUT / f"{tema}_{nombre}.png"), full_page=False)          # primera pantalla
    pg.screenshot(path=str(OUT / f"{tema}_{nombre}_completa.png"), full_page=True)
    print(f"{tema} {nombre}: desborde={m['desborde']} alto={m['alto_pagina']} chicos={m['n_chicos']} "
          f"{m['botones_chicos'][:6]} letra<13px={m['n_letra_chica']} {m['letra_chica'][:4]}")


def main():
    print("limpieza previa", limpiar())
    with sync_playwright() as p:
        b = p.chromium.launch()
        for tema in ("claro", "oscuro"):
            ctx = b.new_context(viewport={"width": 360, "height": 780}, device_scale_factor=2, is_mobile=True,
                                has_touch=True, color_scheme="dark" if tema == "oscuro" else "light", locale="es-PE")
            pg = ctx.new_page()
            errores = []
            pg.on("console", lambda m: errores.append(m.text) if m.type == "error" else None)
            t0 = time.time()
            pg.goto(B + "/", wait_until="networkidle")
            print(f"{tema} portada cargó en {time.time() - t0:.1f} s")
            foto(pg, "01_portada", tema)
            pg.goto(B + "/talleres/", wait_until="networkidle"); foto(pg, "02_talleres", tema)
            if pg.locator("button[data-abrir=dlg-filtros]").count():
                pg.click("button[data-abrir=dlg-filtros]"); foto(pg, "03_filtros", tema)
                pg.keyboard.press("Escape")
            href = pg.locator(".grid a.card, .grid a").first.get_attribute("href")
            pg.goto(B + href, wait_until="networkidle"); foto(pg, "04_ficha", tema)
            for n, u in [("05_avisos", "/avisos/"), ("06_comunidad", "/comunidad/"), ("07_precios", "/precios/"),
                         ("08_maquinistas", "/maquinistas/"), ("09_entrar", "/cuenta/entrar/")]:
                pg.goto(B + u, wait_until="networkidle"); foto(pg, n, tema)
            if tema == "claro":  # flujo con cuenta (una sola vez)
                pg.fill("input[name=celular]", CEL)
                pg.locator("main form button[type=submit]").first.click()
                pg.wait_for_url(re.compile(r"/cuenta/codigo/")); foto(pg, "10_codigo", tema)
                cod = re.search(r"(\d{6})", pg.inner_text("main")).group(1)
                pg.fill("input[name=codigo]", cod)
                if pg.locator("input[name=nombre]").count() and not pg.locator("input[name=nombre]").is_visible():
                    pg.get_by_text("¿Es tu primera vez?").click()
                if pg.locator("input[name=nombre]").count():
                    pg.fill("input[name=nombre]", "Taller Prueba Movil")
                if pg.locator("select[name=rol]").count():
                    pg.select_option("select[name=rol]", "taller")
                pg.check("input[name=acepto]")
                pg.locator("main form button[type=submit]").first.click(); pg.wait_for_load_state("networkidle")
                if "/bienvenida/" in pg.url:
                    foto(pg, "11_bienvenida", tema)
                    pg.fill("input[name=nombre]", "Taller Prueba Movil")
                    pg.check("input[name=rol][value=taller]", force=True)
                    pg.locator("main form button[type=submit]").first.click(); pg.wait_for_load_state("networkidle")
                pg.goto(B + "/mi-ficha/", wait_until="networkidle"); foto(pg, "12_mi_ficha", tema)
                pg.goto(B + "/avisos/nuevo/", wait_until="networkidle"); foto(pg, "13_aviso_nuevo", tema)
                pg.goto(B + "/", wait_until="networkidle")
                if pg.locator("summary.btn").count():
                    pg.locator("summary.btn").first.click(); foto(pg, "14_menu_cuenta", tema)
            print(tema, "errores de consola:", errores[:3])
            ctx.close()
        b.close()
    print("limpieza final", limpiar())


if __name__ == "__main__":
    main()
