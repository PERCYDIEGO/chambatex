"""Capturas de los onboardings (tour de portada, crear cuenta, bienvenida, entrar, olvidé) para el council.
    python tests\\capturas_onboarding.py [base]   (base por defecto http://127.0.0.1:8101)
Crea usuarios de prueba 9550001[7-9]x y los borra al final. 26-11-2026 (claude)."""
import re
import subprocess
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).parent))
from capturas_movil import MEDIR as _M  # noqa: E402
MEDIR = _M.replace("(e.getAttribute('aria-label') || e.innerText || e.name || e.tagName)", "String(e.getAttribute('aria-label') || e.innerText || e.name || e.tagName || '')").replace("e.innerText.trim()", "String(e.innerText || e.textContent || '').trim()")

B = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8101"
RAIZ = Path(__file__).resolve().parents[1]
OUT = RAIZ / "datos" / "capturas" / "onboarding"
OUT.mkdir(parents=True, exist_ok=True)
CELS = {"taller": "955000171", "personal": "955000172", "cliente": "955000173", "taller_personal": "955000174"}
CLAVE = "chamba2026x"


def shell(codigo):
    return subprocess.run([str(RAIZ / ".venv/Scripts/python.exe"), "manage.py", "shell", "-c", codigo],
                          cwd=RAIZ, capture_output=True, text=True).stdout.strip()


def limpiar():
    lista = list(CELS.values())
    return shell("from cuentas.models import Usuario;from directorio.models import Perfil;from avisos.models import Aviso;"
                 f"L={lista!r};Aviso.objects.filter(autor__celular__in=L).delete();"
                 "Perfil.objects.filter(dueno__celular__in=L).delete();"
                 "print(Usuario.objects.filter(celular__in=L).delete())")


def foto(pg, nombre, tema, completa=True):
    pg.wait_for_timeout(450)
    m = pg.evaluate(MEDIR)
    pg.screenshot(path=str(OUT / f"{tema}_{nombre}.png"), full_page=False)
    if completa:
        pg.screenshot(path=str(OUT / f"{tema}_{nombre}_completa.png"), full_page=True)
    print(f"{tema} {nombre} [{pg.url.replace(B, '')}]: desborde={m['desborde']} chicos={m['n_chicos']} "
          f"{m['botones_chicos'][:5]} letra<13={m['n_letra_chica']} {m['letra_chica'][:3]}")


def registrar(pg, tema, rol, cel, sufijo):
    pg.goto(B + "/cuenta/crear-cuenta/", wait_until="networkidle")
    if sufijo == "a":
        foto(pg, "20_crear_cuenta", tema)
        pg.locator("main form button[type=submit]").first.click(); pg.wait_for_load_state("networkidle")
        foto(pg, "21_crear_cuenta_errores", tema)
        pg.fill("input[name=celular]", "12345"); pg.fill("input[name=clave]", "123")
        pg.locator("main form button[type=submit]").first.click(); pg.wait_for_load_state("networkidle")
        foto(pg, "22_crear_cuenta_errores2", tema)
    pg.fill("input[name=celular]", cel); pg.fill("input[name=clave]", CLAVE)
    pg.check("input[name=acepto]", force=True)
    pg.locator("main form button[type=submit]").first.click(); pg.wait_for_load_state("networkidle")
    if "/bienvenida/" not in pg.url:
        print("  no llegó a bienvenida:", pg.url); return
    if sufijo == "a":
        foto(pg, "23_bienvenida", tema)
        pg.locator("main form button[type=submit]").first.click(); pg.wait_for_load_state("networkidle")
        foto(pg, "24_bienvenida_errores", tema)
    pg.fill("input[name=nombre]", f"Prueba {rol.title()}")
    pg.check(f"input[name=rol][value={rol}]", force=True)
    pg.locator("main form button[type=submit]").first.click(); pg.wait_for_load_state("networkidle")
    foto(pg, f"25_tras_bienvenida_{rol}", tema)


def main():
    print("limpieza previa", limpiar())
    with sync_playwright() as p:
        b = p.chromium.launch()
        for tema, vp in (("claro", (360, 780)), ("oscuro", (360, 780)), ("escritorio", (1366, 820))):
            movil = vp[0] < 500
            ctx = b.new_context(viewport={"width": vp[0], "height": vp[1]}, device_scale_factor=2 if movil else 1,
                                is_mobile=movil, has_touch=movil, color_scheme="dark" if tema == "oscuro" else "light",
                                locale="es-PE")
            pg = ctx.new_page()
            errores = []
            pg.on("console", lambda m: errores.append(m.text) if m.type == "error" else None)
            pg.on("pageerror", lambda e: errores.append(str(e)))
            pg.goto(B + "/", wait_until="networkidle"); pg.wait_for_timeout(1200)
            abierto = pg.evaluate("() => !!document.querySelector('#tour-chambatex[open]')")
            print(tema, "tour se abre solo:", abierto)
            if not abierto:
                foto(pg, "00_portada_sin_tour", tema, False)
                pg.click("[data-abrir=tour-chambatex]")
            foto(pg, "01_tour_elegir", tema, False)
            # capítulo 1: crear cuenta
            pg.click("#tour-chambatex [data-ruta=cuenta]")
            for i in range(1, 5):
                foto(pg, f"02_tour_cuenta_{i}", tema, False)
                sig = pg.locator("#tour-chambatex [data-tour-siguiente]:visible, #tour-chambatex .tour-pasos .btn-primary:visible")
                if not sig.count():
                    break
                txt = sig.first.inner_text().strip()
                print("   botón:", txt)
                if i >= 3 or re.search(r"crear|ir|empez|listo|termin", txt, re.I):
                    break
                sig.first.click()
            # capítulo 2: buscar
            pg.goto(B + "/", wait_until="networkidle"); pg.wait_for_timeout(800)
            if not pg.evaluate("() => !!document.querySelector('#tour-chambatex[open]')"):
                pg.click("[data-abrir=tour-chambatex]")
            pg.click("#tour-chambatex [data-ruta=buscar]")
            for i in range(1, 5):
                foto(pg, f"03_tour_buscar_{i}", tema, False)
                sig = pg.locator("#tour-chambatex [data-tour-siguiente]:visible, #tour-chambatex .tour-pasos .btn-primary:visible")
                if not sig.count() or i >= 3:
                    break
                sig.first.click()
            pg.keyboard.press("Escape")
            # páginas de cuenta sin sesión
            for n, u in [("10_entrar", "/cuenta/entrar/"), ("11_olvide", "/cuenta/olvide-mi-clave/"),
                         ("12_verificar", "/cuenta/verificar-celular/")]:
                pg.goto(B + u, wait_until="networkidle"); foto(pg, n, tema)
            pg.goto(B + "/cuenta/entrar/", wait_until="networkidle")
            pg.fill("input[name=celular]", "999888777"); pg.fill("input[name=clave]", "malaclave1")
            pg.locator("main form button[type=submit]").first.click(); pg.wait_for_load_state("networkidle")
            foto(pg, "13_entrar_error", tema)
            # registros por rol (claro: todos; resto: solo taller)
            roles = list(CELS) if tema == "claro" else ["taller"]
            for k, rol in enumerate(roles):
                ctx.clear_cookies()
                registrar(pg, tema, rol, CELS[rol], "a" if k == 0 else "b")
                if k == 0:
                    for n, u in [("30_mi_ficha", "/mi-ficha/"), ("31_aviso_nuevo", "/avisos/nuevo/"),
                                 ("32_portada_con_cuenta", "/")]:
                        pg.goto(B + u, wait_until="networkidle"); foto(pg, n, tema)
                shell(f"from cuentas.models import Usuario;from directorio.models import Perfil;"
                      f"Perfil.objects.filter(dueno__celular='{CELS[rol]}').delete();"
                      f"Usuario.objects.filter(celular='{CELS[rol]}').delete()")
            print(tema, "errores de consola:", errores[:4])
            ctx.close()
        b.close()
    print("limpieza final", limpiar())


if __name__ == "__main__":
    main()
