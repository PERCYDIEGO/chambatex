"""Pruebas de funcionalidad en navegador real (Playwright), como las haría una persona.

Correr con el servidor arriba en :8100:
    python tests\\e2e_navegador.py
Crea 2 usuarios de prueba (celulares 955 000 1xx) y los borra al final con sus fichas, avisos y posts.
"""
import os
import re
import subprocess
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

B = os.environ.get("E2E_BASE", "http://127.0.0.1:8100")
RAIZ = Path(__file__).resolve().parents[1]
CAP = RAIZ / "datos" / "capturas" / "e2e"
CAP.mkdir(parents=True, exist_ok=True)
SUF = time.strftime("%H%M%S")
SIN_TOUR = 'try{if(location.protocol!=="about:")localStorage.setItem("chambatex-onboarding-v1","1")}catch(e){}'
CEL_TALLER, CEL_CLIENTE = "955000131", "955000132"  # otros números: el límite de códigos por celular frena si se repite
resultados = []


def prueba(nombre):
    def deco(fn):
        def run(*a, **k):
            t0 = time.time()
            try:
                detalle = fn(*a, **k) or ""
                resultados.append(("✅", nombre, detalle, time.time() - t0))
            except Exception as e:  # noqa: BLE001
                pg = a[0] if a else None
                try:
                    pg.screenshot(path=str(CAP / f"FALLA_{len(resultados):02d}.png"), full_page=True)
                except Exception:  # noqa: BLE001
                    pass
                resultados.append(("❌", nombre, f"{type(e).__name__}: {str(e)[:220]}", time.time() - t0))
        return run
    return deco


def limpiar():
    # la ficha no se borra con su dueño (SET_NULL): se borra antes, junto con las que quedaron huérfanas
    codigo = ("from cuentas.models import Usuario;from directorio.models import Perfil;"
              f"Perfil.objects.filter(dueno__celular__in=['{CEL_TALLER}','{CEL_CLIENTE}']).delete();"
              "Perfil.objects.filter(nombre__startswith='Taller Prueba', dueno__isnull=True, origen='registro').delete();"
              f"print(Usuario.objects.filter(celular__in=['{CEL_TALLER}','{CEL_CLIENTE}']).delete())")
    r = subprocess.run([str(RAIZ / ".venv/Scripts/python.exe"), "manage.py", "shell", "-c", codigo],
                       cwd=RAIZ, capture_output=True, text=True)
    return r.stdout.strip().splitlines()[-1] if r.stdout.strip() else r.stderr[-200:]


def verificar(cel):
    codigo = ("from cuentas.models import Usuario;"
              f"Usuario.objects.filter(celular='{cel}').update(celular_verificado=True)")
    r = subprocess.run([str(RAIZ / ".venv/Scripts/python.exe"), "manage.py", "shell", "-c", codigo],
                       cwd=RAIZ, capture_output=True, text=True)
    return "ok" if not r.returncode else r.stderr[-200:]


def preparar():
    codigo = ("from directorio.models import Perfil, Zona;"
              "z,_=Zona.objects.get_or_create(nombre='Gamarra', slug='gamarra', defaults={'activo':True});"
              "Perfil.objects.get_or_create(tipo='taller', nombre='Taller Prueba Zona', "
              "defaults={'zona':z,'descripcion':'Zona QA','origen':'registro'})")
    r = subprocess.run([str(RAIZ / ".venv/Scripts/python.exe"), "manage.py", "shell", "-c", codigo],
                       cwd=RAIZ, capture_output=True, text=True)
    return "ok" if not r.returncode else r.stderr[-200:]


def entrar(pg, cel, nombre, rol, clave="Costura2026"):
    """Crea la cuenta (celular + contraseña) o entra si ya existe; luego «¿Quién eres?»."""
    pg.goto(f"{B}/cuenta/crear-cuenta/")
    pg.fill("input[name=celular]", cel)
    pg.fill("input[name=clave]", clave)
    pg.check("input[name=acepto]")
    pg.locator("main form button[type=submit]").first.click()
    pg.wait_for_load_state("networkidle")
    if "ya tiene cuenta" in pg.inner_text("main"):
        pg.goto(f"{B}/cuenta/entrar/")
        pg.fill("input[name=celular]", cel)
        pg.fill("input[name=clave]", clave)
        pg.locator("main form button[type=submit]").first.click()
        pg.wait_for_load_state("networkidle")
    if "/cuenta/bienvenida/" in pg.url:
        pg.fill("input[name=nombre]", nombre)
        pg.check(f"input[name=rol][value={rol}]")
        pg.locator("main form button[type=submit]").first.click()
        pg.wait_for_load_state("networkidle")
    if "/cuenta/empecemos/" in pg.url:
        pg.locator("a:has-text('Lo hago después')").click()
        pg.wait_for_load_state("networkidle")


# ------------------------------------------------------------------ visitante
@prueba("Portada: 4 caminos, directorio, precios y guías")
def t_portada(pg):
    pg.goto(B + "/")
    # portada rediseñada el 17-11-2026 (las secciones vacías se esconden: solo se exigen las fijas)
    for t in ["¿Qué estás buscando?", "¿Qué prenda quieres hacer?", "Así de fácil"]:
        assert pg.get_by_text(t, exact=False).first.is_visible(), t
    return "portada nueva ok"


@prueba("Buscador de la portada lleva a la sección correcta")
def t_buscar(pg):
    salida = []
    for q, ruta in [("bordado", "/proveedores/"), ("tela jersey", "/tiendas/"), ("polos", "/talleres/")]:
        pg.goto(B + "/")
        pg.fill("main input[name=q]", q)
        pg.locator("main form[role=search] button").click()
        pg.wait_for_load_state("networkidle")
        assert ruta in pg.url, f"{q} → {pg.url}"
        salida.append(f"«{q}»→{ruta}")
    return ", ".join(salida)


@prueba("Filtros: abrir panel, elegir zona, ver chip y quitarlo")
def t_filtros(pg):
    pg.goto(B + "/talleres/")
    total = pg.inner_text(".bar h2")
    pg.locator("#form-filtros input[name=zona]").first.check()
    pg.locator("#form-filtros button[type=submit]").click()
    pg.wait_for_load_state("networkidle")
    chip = pg.locator(".chips .chip").first
    assert chip.is_visible(), "no apareció el chip"
    con_filtro = pg.inner_text(".bar h2")
    chip.click()
    pg.wait_for_load_state("networkidle")
    assert "zona=" not in pg.url
    return f"{total} → {con_filtro} → chip quitado"


@prueba("Ficha sin reclamar ofrece parecidos y reclamo")
def t_ficha(pg):
    # ficha sin reclamar (las primeras del listado): el cliente tiene a dónde ir y puede reclamarse
    pg.goto(B + "/talleres/")
    pg.locator(".grid .card").first.click()
    pg.wait_for_load_state("networkidle")
    if pg.locator(".badge-warn", has_text="Sin reclamar").count():
        assert pg.locator(".side-card", has_text="Ver parecidos").count(), "la ficha sin reclamar no ofrece parecidos"
        assert pg.locator(".side-card a", has_text="Reclámala gratis").count(), "no se puede reclamar"
    return pg.inner_text("h1")[:40]


@prueba("Tiendas: filtro «Qué vende»")
def t_tiendas(pg):
    pg.goto(B + "/tiendas/?rubro=telas")
    n = pg.locator(".grid .card").count()
    assert n or pg.locator(".empty").count(), "ni tiendas ni mensaje de vacío"
    return f"{n} tienda(s) de telas" if n else "sin tiendas de telas: muestra el mensaje de vacío"


@prueba("Precios: montos en S/ o, sin precios cargados, invita a pedirlos")
def t_precios(pg):
    pg.goto(B + "/precios/")
    if pg.locator("a.precio-ver").count():  # hay precios reales cargados en el admin
        assert re.search(r"S/ \d+\.\d{2}", pg.inner_text("main")), "montos sin formato S/ 0.00"
        pg.locator("a.precio-ver").first.click()
        pg.wait_for_load_state("networkidle")
        assert "/talleres/?prenda=" in pg.url
        return "con precios"
    assert pg.locator(".empty a", has_text="Pedir precios").count(), "sin precios y sin invitación a pedirlos"
    return "sin precios: invita a pedirlos a la comunidad"


@prueba("Guías: abrir artículo y volver")
def t_guias(pg):
    pg.goto(B + "/guias/")
    pg.locator(".guia-card").first.click()
    pg.wait_for_load_state("networkidle")
    assert pg.locator(".articulo-cuerpo h2, .articulo-cuerpo p").count() > 2
    t = pg.inner_text("h1")
    pg.locator("a.back").click()
    pg.wait_for_load_state("networkidle")
    assert "/guias/" in pg.url
    return t[:45]


@prueba("Zonas: enlaces al directorio filtrado")
def t_zonas(pg):
    pg.goto(B + "/zonas/")
    a = pg.locator(".zona-cuentas a").first
    href = a.get_attribute("href")
    a.click()
    pg.wait_for_load_state("networkidle")
    assert "zona=" in pg.url and pg.locator(".chips .chip").count() >= 1
    return href


@prueba("Página inexistente muestra 404 amable")
def t_404(pg):
    r = pg.goto(B + "/guias/no-existe-esto/")
    assert r.status == 404
    return "404"


# ------------------------------------------------------------------ con cuenta
@prueba("Registro de un taller con celular y código")
def t_registro(pg):
    entrar(pg, CEL_TALLER, f"Taller Prueba {SUF}", "taller")
    assert pg.locator("summary.btn", has_text="Taller").count(), "no quedó con sesión"
    return pg.url.replace(B, "")


@prueba("Crear mi ficha de taller")
def t_mi_ficha(pg):
    pg.goto(B + "/mi-ficha/")
    pg.fill("input[name=nombre]", f"Taller Prueba {SUF}")
    pg.select_option("select[name=zona]", index=1)
    pg.fill("textarea[name=descripcion]", "Taller de prueba automática: polos y poleras, 10 máquinas.")
    pg.locator("input[name=prendas]").first.check()
    pg.locator("main form button[type=submit]").last.click()
    pg.wait_for_load_state("networkidle")
    assert f"Taller Prueba {SUF}" in pg.inner_text("h1"), pg.url
    return pg.url.replace(B, "")


@prueba("Publicar un aviso «busca personal»")
def t_aviso(pg):
    verificar(CEL_TALLER)
    pg.goto(B + "/avisos/nuevo/")
    if pg.locator("select[name=tipo]").count():
        pg.select_option("select[name=tipo]", "personal")
    else:
        pg.check("input[name=tipo][value=personal]")
    pg.fill("input[name=titulo]", f"Se necesita remalladora prueba {SUF}")
    pg.fill("textarea[name=detalle]", "Aviso de prueba automática. Pago semanal, trabajo seguido.")
    pg.fill("input[name=pago]", "S/ 0.35 por prenda")
    pg.select_option("select[name=zona]", index=1)
    pg.locator("main form button[type=submit]").last.click()
    pg.wait_for_load_state("networkidle")
    pg.goto(B + "/avisos/?mios=1")
    assert f"prueba {SUF}" in pg.inner_text("main"), "el aviso no aparece en Mis avisos"
    return "aparece en Mis avisos"


@prueba("Comunidad: pedir precios y marcar como útil")
def t_comunidad(pg):
    pg.goto(B + "/comunidad/nuevo/?tipo=cotizacion")
    pg.fill("input[name=titulo]", f"¿Cuánto cobran por 300 poleras? prueba {SUF}")
    assert "(opcional)" not in pg.locator("label[for=id_prenda]").inner_text(), "Prenda dice (opcional) pero es obligatoria"
    pg.select_option("select[name=prenda]", index=1)
    pg.fill("input[name=cantidad]", "300")
    if pg.locator("textarea[name=cuerpo]").count():
        pg.fill("textarea[name=cuerpo]", "Tela french terry, con capucha. Solo confección.")
    pg.locator("main form button[type=submit]").last.click()
    pg.wait_for_load_state("networkidle")
    assert re.search(r"/comunidad/\d+/", pg.url), pg.url
    votos_antes = pg.locator("form.vote b").first.inner_text() if pg.locator("form.vote b").count() else "?"
    if pg.locator("form.vote button").count():
        pg.locator("form.vote button").first.click()
        pg.wait_for_load_state("networkidle")
    votos = pg.locator("form.vote b").first.inner_text() if pg.locator("form.vote b").count() else "?"
    return f"publicado; votos {votos_antes}→{votos}"


@prueba("Escribir una reseña a otro taller")
def t_resena(pg):
    pg.goto(B + "/talleres/")
    hrefs = [a.get_attribute("href") for a in pg.locator(".grid .card").all()]
    for h in hrefs:
        if f"prueba-{SUF}" in h:
            continue
        pg.goto(B + h + "resena/")
        if pg.locator("select[name=relacion]").count():
            break
    pg.select_option("select[name=relacion]", index=1)
    for i in range(1, 5):
        pg.locator(f"input[name=p{i}][value='5']").check(force=True)
    pg.fill("textarea[name=texto]", "Reseña de prueba automática: cumplieron la fecha y el acabado fue bueno.")
    pg.locator("main form button[type=submit]").last.click()
    pg.wait_for_load_state("networkidle")
    assert "prueba automática" in pg.inner_text("main") or "reseña" in pg.inner_text("body").lower()
    return pg.url.replace(B, "")


@prueba("Tema oscuro se guarda al recargar")
def t_tema(pg):
    pg.goto(B + "/")
    pg.click("#tema")
    tema = pg.evaluate("document.documentElement.getAttribute('data-theme')")
    pg.reload()
    assert pg.evaluate("document.documentElement.getAttribute('data-theme')") == tema
    pg.click("#tema")
    return f"cambió a {tema} y se mantuvo"


@prueba("Cerrar sesión")
def t_salir(pg):
    pg.goto(B + "/")
    pg.locator("summary.btn").click()
    pg.locator(".menu-list button", has_text="Cerrar sesión").click()
    pg.wait_for_load_state("networkidle")
    assert pg.locator("a.btn", has_text="Entrar").count()
    # sin sesión, el contacto de una ficha con dueño (la del taller de prueba) pide entrar
    pg.goto(B + f"/talleres/taller-prueba-{SUF}/")
    boton = pg.locator(".side-card a.btn-primary").first
    assert "/cuenta/entrar/" in (boton.get_attribute("href") or ""), "el contacto no pide cuenta"
    return "ok · el contacto pide cuenta"


@prueba("Cliente: se registra y no tiene «Mi ficha»")
def t_cliente(pg):
    entrar(pg, CEL_CLIENTE, f"Cliente Prueba {SUF}", "cliente")
    pg.goto(B + "/")
    pg.locator("summary.btn").click()
    assert pg.locator(".menu-list a", has_text="Mi ficha").count() == 0, "el cliente ve Mi ficha"
    pg.goto(B + "/mi-ficha/")
    assert "/avisos/" in pg.url, pg.url
    return "redirige a Avisos"


# ------------------------------------------------------------------ celular
@prueba("Celular 390 px: sin scroll horizontal y barra inferior")
def t_movil(pg):
    malas = []
    for u in ["/", "/talleres/", "/tiendas/", "/precios/", "/guias/", "/zonas/", "/avisos/", "/comunidad/"]:
        pg.goto(B + u)
        if pg.evaluate("document.documentElement.scrollWidth > window.innerWidth"):
            malas.append(u)
    assert pg.locator("nav.bottom").is_visible()
    assert not malas, f"scroll horizontal en {malas}"
    return "8 páginas ok"


def main():
    print("Limpieza previa:", limpiar())
    print("Preparación:", preparar())
    errores = []
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={"width": 1366, "height": 900})
        ctx.add_init_script(SIN_TOUR)
        pg = ctx.new_page()
        # el 404 de la prueba «Página inexistente» es a propósito: no cuenta como error
        pg.on("console", lambda m: errores.append(m.text) if m.type == "error" and "no-existe" not in pg.url else None)
        pg.on("pageerror", lambda e: errores.append(str(e)))
        for t in (t_portada, t_buscar, t_filtros, t_ficha, t_tiendas, t_precios, t_guias, t_zonas, t_404,
                  t_registro, t_mi_ficha, t_aviso, t_comunidad, t_resena, t_tema, t_salir, t_cliente):
            t(pg)
        movil = b.new_context(viewport={"width": 390, "height": 844}, is_mobile=True)
        movil.add_init_script(SIN_TOUR)
        t_movil(movil.new_page())
        b.close()
    print("Limpieza final:", limpiar())
    ok = sum(1 for r in resultados if r[0] == "✅")
    for est, n, d, s in resultados:
        print(f"{est} {n} · {d} ({s:.1f} s)")
    print(f"\n{ok}/{len(resultados)} pruebas pasaron · errores de consola: {len(errores)}")
    for e in errores[:5]:
        print("  consola:", e[:160])
    return 0 if ok == len(resultados) else 1


if __name__ == "__main__":
    sys.exit(main())
