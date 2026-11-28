"""Capturas del alta en 3 pasos (Claude 27-11-2026, flujo aprobado por Percy): un PDF con cada pantalla real
de taller, maquinista, cliente y taller que busca personal. Necesita el servidor local en :8101 (BD local).
    python scripts\\capturas_onboarding.py
Salida: datos/capturas_onboarding/onboarding_chambatex.pdf"""
import os
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageStat
from playwright.sync_api import sync_playwright

R = Path(__file__).resolve().parents[1]
B = os.environ.get("CHAMBATEX_URL", "http://127.0.0.1:8101")
OUT = R / "datos" / "capturas_onboarding"
CLAVE = "Gamarra2026x"
PERFILES = {  # perfil: (celular, rol, nombre, título del recorrido)
    "taller": ("955000191", "taller", "Confecciones Rosa", "Taller"),
    "maquinista": ("955000193", "personal", "Luis Quispe", "Maquinista"),
    "cliente": ("955000192", "cliente", "María Torres", "Cliente / marca"),
    "personal": ("955000194", "taller_personal", "Taller Lucho", "Taller que busca personal"),
}
PASOS = []  # (perfil, texto, png)


def shell(codigo):
    return subprocess.run([str(R / ".venv/Scripts/python.exe"), "manage.py", "shell", "-c", codigo],
                          cwd=R, capture_output=True, text=True).stdout.strip()


def limpiar():
    lista = [v[0] for v in PERFILES.values()]
    return shell("from cuentas.models import Usuario;from directorio.models import Perfil;from avisos.models import Aviso;"
                 f"L={lista!r};Aviso.objects.filter(autor__celular__in=L).delete();"
                 "Perfil.objects.filter(dueno__celular__in=L).delete();"
                 "print(Usuario.objects.filter(celular__in=L).delete())")


def foto(pg, perfil, texto):
    pg.wait_for_timeout(700)
    mios = [p for p in PASOS if p[0] == perfil]
    f = OUT / f"{perfil}_{len(mios) + 1:02d}.png"
    pg.screenshot(path=str(f))
    if mios:  # pantalla igual a la anterior: una sola página con el texto nuevo
        a = Image.open(mios[-1][2]).convert("L").resize((195, 422))
        b = Image.open(f).convert("L").resize((195, 422))
        if ImageStat.Stat(ImageChops.difference(a, b)).mean[0] < 1.0:
            PASOS.remove(mios[-1])
            mios[-1][2].unlink(missing_ok=True)
            f = f.rename(mios[-1][2])
    PASOS.append((perfil, texto, f))


def elegir_primera(pg, sel):
    loc = pg.locator(sel)
    valor = loc.locator("option:not([value=''])").first.get_attribute("value")
    loc.select_option(valor)


def recorrer(perfil):
    cel, rol, nombre, _ = PERFILES[perfil]
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True,
                            locale="es-PE", color_scheme="light")
        pg = ctx.new_page()
        try:
            pg.goto(B + "/", wait_until="networkidle")
            if perfil == "taller":  # la guía de la portada solo se muestra una vez
                foto(pg, perfil, "Portada: la guía ofrece\n«Crear mi cuenta»")
                pg.locator("#tour-chambatex [data-ruta=cuenta]").first.click()
                pg.wait_for_timeout(900)
                foto(pg, perfil, "Guía 1 de 2: crea tu cuenta")
                pg.locator("#tour-chambatex [data-tour-siguiente]").click()
                pg.wait_for_timeout(900)
                foto(pg, perfil, "Guía 2 de 2: luego dices qué haces")
                pg.locator("#tour-chambatex [data-tour-siguiente]").click()
            else:
                pg.goto(B + "/cuenta/crear-cuenta/?next=/cuenta/bienvenida/")
            pg.wait_for_url("**/crear-cuenta/**")
            pg.wait_for_load_state("networkidle")
            foto(pg, perfil, "PASO 1 DE 3\nCrea tu cuenta")
            pg.fill("input[name=celular]", cel)
            pg.fill("input[name=clave]", CLAVE)
            pg.locator("label:has(input[name=acepto])").click()
            pg.locator("main form button[type=submit]").click()
            pg.wait_for_url("**/bienvenida/**")
            pg.wait_for_load_state("networkidle")
            foto(pg, perfil, "PASO 2 DE 3\n¿Qué haces? y tu nombre")
            pg.locator(f"label[for=rol-{rol}]").click()
            pg.fill("input[name=nombre]", nombre)
            pg.locator("#campo-nombre").scroll_into_view_if_needed()
            foto(pg, perfil, "PASO 2 DE 3\nElige y escribe tu nombre")
            pg.locator("main form button[type=submit]").click()
            pg.wait_for_url("**/empecemos/**")
            pg.wait_for_load_state("networkidle")
            foto(pg, perfil, "PASO 3 DE 3\nLo único que te falta")
            if perfil in ("cliente", "personal"):
                pg.fill("input[name=titulo]", "Busco taller para 300 polos piqué" if perfil == "cliente" else "Busco remalladora para polos")
                elegir_primera(pg, "select[name=zona]")
            else:
                if perfil == "maquinista":
                    elegir_primera(pg, "select[name=especialidad]")
                elegir_primera(pg, "select[name=zona]")
            pg.locator("main form button[type=submit]").scroll_into_view_if_needed()
            foto(pg, perfil, "PASO 3 DE 3\nLleno y listo para enviar")
            pg.locator("main form button[type=submit]").click()
            pg.wait_for_load_state("networkidle")
            if "verificar-celular" in pg.url:
                foto(pg, perfil, "Confirma tu celular por WhatsApp:\ntu aviso ya está guardado")
            else:
                foto(pg, perfil, "¡Listo! Llega a lo que vino a buscar")
        finally:
            ctx.close()
            b.close()


def fuente(n, negrita=True):
    return ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf" if negrita else "C:/Windows/Fonts/segoeui.ttf", n)


def pagina(titulo, n, total, texto, png):
    W, H = 1240, 1754  # A4 a 150 ppp
    hoja = Image.new("RGB", (W, H), "#2E3A8C")
    d = ImageDraw.Draw(hoja)
    d.text((60, 50), f"ChambaTex · {titulo}", font=fuente(38), fill="white")
    d.text((W - 60, 50), f"{n} de {total}", font=fuente(38, False), fill="#F2A93B", anchor="ra")
    d.multiline_text((W // 2, 140), texto, font=fuente(50), fill="white", anchor="ma", align="center", spacing=12)
    cel = Image.open(png)
    alto = H - 340 - 50
    cel = cel.resize((round(cel.width * alto / cel.height), alto), Image.LANCZOS)
    x = (W - cel.width) // 2
    d.rounded_rectangle((x - 10, 330, x + cel.width + 10, 340 + alto + 10), 24, fill="#FFFFFF")
    hoja.paste(cel, (x, 340))
    return hoja


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    perfiles = sys.argv[1:] or list(PERFILES)
    print("limpieza previa", limpiar())
    try:
        for perfil in perfiles:
            recorrer(perfil)
            print(perfil, len([p for p in PASOS if p[0] == perfil]), "pantallas")
    finally:
        print("limpieza final", limpiar())
    hojas = []
    for perfil in perfiles:
        mios = [p for p in PASOS if p[0] == perfil]
        hojas += [pagina(PERFILES[perfil][3], i, len(mios), texto, png) for i, (_, texto, png) in enumerate(mios, 1)]
    pdf = OUT / "onboarding_chambatex.pdf"
    hojas[0].save(pdf, save_all=True, append_images=hojas[1:], resolution=150)
    print("PDF ->", pdf, len(hojas), "páginas")


if __name__ == "__main__":
    main()
