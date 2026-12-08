"""Video de PRESENTACIÓN de la web ChambaTex (Percy 08-12-2026: «haz un video de presentación de la página web»).
Recorrido de visitante por www.chambatex.pe con el diseño Denim: portada → talleres → ficha → personal → avisos →
pedidos de clientes → máquinas → armado (precio por operación) → cierre con el lema.
Usa la misma grabación, subtítulos, voz y música que los videos de onboarding (video_onboarding_completo.py).

    py scripts\\video_presentacion.py          (VIDEO_TRABAJO = carpeta temporal fuera del proyecto)
Salida: datos/videos/chambatex_onb_presentacion.mp4"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import video_onboarding_completo as vc  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

vo = vc.vo


def salta_tour(g):
    saltar = g.pg.locator("#tour-chambatex[open] [data-tour-saltar]:visible")
    if saltar.count():
        saltar.first.click()
        g.espera(0.3)


def limpia(g):
    """Saca de la pantalla tarjetas de prueba o con texto mal codificado (solo en el video)."""
    g.pg.evaluate(r"""document.querySelectorAll('main li, main article, main a.card-denim').forEach(e => {
        if (/QA|Ã|hipertex|test/i.test(e.textContent) && e.textContent.length < 600) e.remove() })""")


def ir(g, ruta):
    falta = g.fin_voz - g.ahora()  # que termine la frase antes de cambiar de página (subtítulo = pantalla)
    if falta > 0:
        g.pg.wait_for_timeout(int(falta * 1000))
    g.pg.goto(vo.B + ruta, wait_until="networkidle")
    salta_tour(g)
    limpia(g)


def video_presentacion(g):
    pg = g.pg
    ir(g, "/")
    g.sub("Esto es ChambaTex:\nla chamba textil del Perú", voz="Esto es Chamba, Tex. La chamba textil del Perú.")
    g.espera(2.2)
    g.sub("Te conectamos. Tú cierras\nel trato, sin comisión", voz="Te conectamos. Tú cierras el trato, sin comisión.")
    g.espera(1.0)
    g.baja(260)
    g.sub("Clientes, talleres, personal y\nmáquinas, en un solo lugar")
    g.espera(1.2)
    g.baja(380)
    g.sub("Elige qué necesitas hoy")
    g.espera(1.6)
    g.toca("main a.p-taller", despues=0.3)
    pg.wait_for_load_state("networkidle")
    salta_tour(g)
    limpia(g)
    g.sub("Talleres de todo el Perú,\ncon fotos, zona y reseñas")
    g.espera(1.0)
    g.baja(420)
    # nunca la marca Hipertex en ChambaTex (proyecto aparte): se elige otra ficha
    tarjeta = pg.locator("main a.card-denim").filter(has_not_text=re.compile(r"hipertex|QA|test", re.I)).first
    tarjeta.evaluate("e => e.scrollIntoView({block: 'center'})")
    g.espera(1.0)
    g.toca(tarjeta, despues=0.3)
    pg.wait_for_load_state("networkidle")
    g.sub("Cada taller tiene su ficha:\nqué hace, dónde y cómo contactarlo")
    g.espera(1.4)
    g.baja(360)
    wa = pg.locator("main :is(a,button):has-text('WhatsApp'):visible")
    if wa.count():
        wa.first.evaluate("e => e.scrollIntoView({block: 'center'})")
    g.sub("Y le escribes directo por\nWhatsApp, sin intermediarios", voz="Y le escribes directo por WhatsApp. Sin intermediarios.")
    g.espera(1.6)
    ir(g, "/maquinistas/")
    g.sub("Maquinistas, muestristas y\ncortadores listos para trabajar")
    g.espera(1.0)
    g.baja(420)
    ir(g, "/avisos/?tipo=personal")
    g.sub("¿Buscas chamba? Aquí están\nlos talleres que buscan personal", voz="¿Buscas chamba? Aquí están los talleres que buscan personal.")
    g.espera(1.0)
    g.baja(420)
    ir(g, "/avisos/?tipo=taller")
    g.sub("¿Tienes taller? Mira los clientes\nque buscan quién les confeccione")
    g.espera(1.0)
    g.baja(420)
    ir(g, "/avisos/?tipo=venta&categoria=maquina")
    g.sub("Máquinas en venta en todo\nel Perú, con foto y precio")
    g.espera(1.0)
    g.baja(420)
    ir(g, "/armado/polo-basico/")
    g.sub("Y cuánto se paga por cada\noperación, prenda por prenda")
    g.espera(1.6)
    g.baja(380)
    g.espera(0.6)
    ir(g, "/")
    g.sub("Todo el rubro textil,\nen www.chambatex.pe", voz="Todo el rubro textil, en Chamba, Tex.")
    g.espera(1.8)


vc.VIDEOS["presentacion"] = ("Conoce ChambaTex", "La chamba textil\ndel Perú", video_presentacion,
                             "Talleres, personal, clientes\ny máquinas. Gratis.")
vc.GANCHO["presentacion"] = "¿Trabajas en confección? ¡Conoce Chamba, Tex, la chamba textil del Perú!"
vc.CIERRE["presentacion"] = "Entra gratis a Chamba Tex, y encuentra lo que buscas hoy."


# Solo en la COPIA de la BD del video: la base local tiene fichas de prueba (QA, Test) y la de Hipertex, que no
# pueden salir en publicidad. Se ocultan y se crean fichas de ejemplo (números de prueba 955000170-179).
DEMO_PRES = r"""
import re
from cuentas.models import Usuario
from directorio.models import Perfil, Zona, Especialidad, Prenda
malo = re.compile(r'qa|test|hipertex|vendedor|anuncios de hoy|ficha sjl', re.I)
for p in Perfil.objects.filter(activo=True, dueno__isnull=False):
    if malo.search(p.nombre):
        p.activo = False; p.save(update_fields=['activo'])
Usuario.objects.filter(celular__startswith='95500017').delete()
Z = {z.nombre: z for z in Zona.objects.all()}
def cuenta(n, nombre, rol):
    u = Usuario.objects.create_user(n, nombre, password='Demo-2026x'); u.rol, u.celular_verificado = rol, True; u.save()
    return u
T = [('955000171', 'Confecciones Rosita', 'La Victoria', 'Polos, polos piqué y casacas para marcas. Desde 300 prendas, con corte y acabado.', ['polos', 'casacas'], 2500),
     ('955000172', 'Textiles Huamán', 'San Juan de Lurigancho', 'Buzos y poleras en algodón french terry. Entregamos en 15 días.', ['buzos', 'poleras'], 1800),
     ('955000173', 'Taller Santa Rosa', 'Ate', 'Jeans y pantalones drill. Remalle, recta y atraque. Pedidos de todo el Perú.', ['jeans', 'pantalones'], 1200)]
for cel, nombre, zona, desc, prendas, cap in T:
    p = Perfil.objects.create(tipo='taller', nombre=nombre, dueno=cuenta(cel, nombre, 'taller'), zona=Z.get(zona),
                              descripcion=desc, verificado=True, capacidad_semana=cap)
    p.prendas.set(Prenda.objects.filter(slug__in=prendas))
M = [('955000176', 'Carmen Quispe', 'Comas', 'remalladora', 'Remalladora con 8 años en polos y buzos.', 8),
     ('955000177', 'José Ccori', 'Ate', 'rectista', 'Rectista en jeans y casacas, también atraque.', 5)]
for cel, nombre, zona, esp, desc, anios in M:
    Perfil.objects.create(tipo='maquinista', nombre=nombre, dueno=cuenta(cel, nombre, 'maquinista'), zona=Z.get(zona),
                          especialidad=Especialidad.objects.filter(slug=esp).first(), descripcion=desc,
                          verificado=True, anios_experiencia=anios)
print('PRES', Perfil.objects.registrados().filter(tipo__in=['taller', 'maquinista']).count())
"""


def main():
    vc.NUMERO = "955000190"  # sin WhatsApp: solo la copia de la BD lo usa para las fichas de ejemplo
    vc.TRABAJO.mkdir(parents=True, exist_ok=True)
    vo.B = f"http://127.0.0.1:{vc.PUERTO}"
    vc.preparar_bd()
    vo.shell(vc.DEMO.format(n=vc.NUMERO, lista=list(vc.CEL_PRUEBA.values())))
    print(vo.shell(DEMO_PRES)[-200:])
    vo.TMP.mkdir(parents=True, exist_ok=True)
    proc = vc.servidor()
    try:
        with sync_playwright() as p:
            crudo, g, t0 = vc.grabar("presentacion", p, None, True)
            final = vc.armar("presentacion", crudo, g, t0)
    finally:
        vc.cerrar(proc)
    print("presentacion ->", final)
    json.dump([str(final)], open(vc.TRABAJO / "hecho_presentacion.json", "w"))


if __name__ == "__main__":
    main()
