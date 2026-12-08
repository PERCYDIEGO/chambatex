"""Videos de onboarding para la presentación (Percy 26-11-2026): taller, cliente y maquinista.
    python scripts\\videos_onboarding.py [taller|cliente|maquinista ...]   (servidor local en :8101)
Graba con Playwright en celular (390x844), anota los tiempos de cada subtítulo y arma con ffmpeg un MP4 vertical
1080x1920: subtítulo arriba, la pantalla del celular al centro, portada y cierre. Usuarios de prueba 9550001 9x
que se borran al final. Salida: datos/videos/chambatex_<perfil>.mp4"""
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

B = "http://127.0.0.1:8101"
URL_PUBLICA = "www.chambatex.pe"  # Percy 01-12-2026: producción es www.chambatex.pe, no Vercel
R = Path(__file__).resolve().parents[1]
OUT = R / "datos" / "videos"
TMP = OUT / "_tmp"
CEL = {"taller": "955000191", "cliente": "955000192", "maquinista": "955000193"}
CLAVE = "Gamarra2026x"
FUENTE = "C\\:/Windows/Fonts/segoeuib.ttf"
FUENTE_N = "C\\:/Windows/Fonts/segoeui.ttf"

TOQUE = """
(() => {
  const css = `.vid-toque{position:fixed;width:46px;height:46px;margin:-23px 0 0 -23px;border-radius:50%;
    background:rgba(242,169,59,.45);border:3px solid #F2A93B;pointer-events:none;z-index:2147483647;
    animation:vidtoque .6s ease-out forwards}
    @keyframes vidtoque{from{transform:scale(.4);opacity:1}to{transform:scale(1.5);opacity:0}}`;
  const pon = () => { if (document.getElementById('vid-css')) return;
    const s = document.createElement('style'); s.id = 'vid-css'; s.textContent = css; document.head.appendChild(s); };
  document.addEventListener('DOMContentLoaded', pon);
  document.addEventListener('pointerdown', e => { pon();
    const d = document.createElement('div'); d.className = 'vid-toque';
    d.style.left = e.clientX + 'px'; d.style.top = e.clientY + 'px';
    (document.querySelector('dialog[open]') || document.body).appendChild(d); setTimeout(() => d.remove(), 700); }, true);
})();
"""


def shell(codigo):
    return subprocess.run([str(R / ".venv/Scripts/python.exe"), "manage.py", "shell", "-c", codigo],
                          cwd=R, capture_output=True, text=True).stdout.strip()


def limpiar():
    lista = list(CEL.values())
    return shell("from cuentas.models import Usuario;from directorio.models import Perfil;from avisos.models import Aviso;"
                 f"L={lista!r};Aviso.objects.filter(autor__celular__in=L).delete();"
                 "Perfil.objects.filter(dueno__celular__in=L).delete();"
                 "print(Usuario.objects.filter(celular__in=L).delete())")


class Guion:
    def __init__(self, pg):
        self.pg, self.t0, self.subs = pg, time.monotonic(), []

    def sub(self, texto):
        ahora = time.monotonic() - self.t0
        if self.subs:
            self.subs[-1][1] = ahora
        self.subs.append([ahora, None, texto])

    def fin(self):
        if self.subs:
            self.subs[-1][1] = time.monotonic() - self.t0

    def espera(self, s=1.2):
        self.pg.wait_for_timeout(int(s * 1000))

    def toca(self, loc, antes=0.5, despues=1.0):
        loc = self.pg.locator(loc) if isinstance(loc, str) else loc
        loc.first.scroll_into_view_if_needed()
        self.espera(antes)
        loc.first.click()
        self.espera(despues)

    def escribe(self, sel, texto):
        loc = self.pg.locator(sel).first
        loc.scroll_into_view_if_needed()
        loc.click()
        loc.press_sequentially(texto, delay=85)
        self.espera(0.4)

    def baja(self, px, pasos=6):
        for _ in range(pasos):
            self.pg.mouse.wheel(0, px / pasos)
            self.pg.wait_for_timeout(120)
        self.espera(0.6)


def tour_y_registro(g, perfil):
    pg = g.pg
    pg.goto(B + "/", wait_until="networkidle")
    g.sub(f"Entra a {URL_PUBLICA}\nUna guía te muestra cómo funciona")
    g.espera(2.8)
    g.toca("#tour-chambatex [data-ruta=cuenta]", despues=1.6)
    g.sub("Arriba está «Entrar»:\nahí creas tu cuenta gratis")
    g.espera(2.2)
    g.toca("#tour-chambatex [data-tour-siguiente]", despues=2.2)
    g.toca("#tour-chambatex [data-tour-siguiente]", despues=1.8)
    g.toca("#tour-chambatex [data-tour-siguiente]", despues=1.2)
    pg.wait_for_url("**/crear-cuenta/**")
    pg.wait_for_load_state("networkidle")
    g.sub("Crea tu cuenta: solo tu celular\ny una contraseña")
    g.espera(1.2)
    g.escribe("input[name=celular]", CEL[perfil])
    g.escribe("input[name=clave]", CLAVE)
    g.toca("label:has(input[name=acepto])", antes=0.3, despues=0.6)
    g.toca("main form button[type=submit]", despues=0.5)
    pg.wait_for_url("**/bienvenida/**")
    pg.wait_for_load_state("networkidle")


def bienvenida(g, valor, texto_sub, nombre):
    g.sub(texto_sub)
    g.espera(1.8)
    g.toca(f"label[for=rol-{valor}]", despues=1.6)
    g.escribe("input[name=nombre]", nombre)
    g.toca("main form button[type=submit]", despues=0.4)
    g.pg.wait_for_load_state("networkidle")


def video_taller(g):
    pg = g.pg
    tour_y_registro(g, "taller")
    bienvenida(g, "taller", "Elige «Tengo un taller»\ny escribe el nombre de tu taller", "Confecciones Rosa")
    g.sub("Tu ficha ya está creada.\nAgrega tu zona y una foto")
    g.espera(2.2)
    g.baja(900, 8)
    g.espera(1.0)
    g.toca("nav.bottom a[href^='/avisos/']", despues=0.6)
    pg.goto(B + "/avisos/?tipo=taller", wait_until="networkidle")
    g.sub("Estos son pedidos reales de clientes:\nprenda, cantidad y zona")
    g.espera(1.5)
    g.baja(600, 6)
    g.espera(1.2)
    pedido = pg.locator("li.pedido").first
    if pedido.count():
        pedido.scroll_into_view_if_needed()
        pg.mouse.wheel(0, 140)
        g.sub("Completa tu ficha y escríbeles.\n1 pedido por semana es gratis")
        g.espera(3.2)
        g.baja(500, 6)
        g.espera(1.6)
    g.fin()


def video_cliente(g):
    pg = g.pg
    tour_y_registro(g, "cliente")
    bienvenida(g, "cliente", "Elige «Busco taller para mi ropa»", "María Torres")
    g.sub("Confirma tu celular una sola vez\npor WhatsApp")
    g.espera(3.2)
    shell(f"from cuentas.models import Usuario;Usuario.objects.filter(celular='{CEL['cliente']}').update(celular_verificado=True)")
    pg.goto(B + "/avisos/nuevo/", wait_until="networkidle")
    g.sub("Ya confirmado, publica tu pedido gratis:\nqué prenda, cuántas y dónde")
    g.espera(1.6)
    g.escribe("input[name=titulo]", "Busco taller para 500 polos")
    zona = pg.locator("select[name=zona]")
    zona.scroll_into_view_if_needed()
    g.espera(0.5)
    opciones = zona.locator("option").all_inner_texts()
    elegida = next((o for o in opciones if "Victoria" in o), opciones[1])
    zona.select_option(label=elegida)
    g.espera(0.8)
    g.escribe("textarea[name=detalle]", "Polos de algodón, tallas S a XL. Entrega en 3 semanas.")
    g.toca("main form button[type=submit]", despues=0.4)
    pg.wait_for_load_state("networkidle")
    g.sub("¡Listo! Los talleres ven tu pedido\ny te escriben")
    g.espera(3.0)
    pg.goto(B + "/talleres/", wait_until="networkidle")
    g.sub("O busca tú mismo: talleres reales\ncon zona y fotos")
    g.espera(1.8)
    g.baja(700, 7)
    ficha = pg.locator("main a[href^='/talleres/'][href$='/']:not([href='/talleres/'])")
    sin_personal = ficha.filter(has_not_text=__import__("re").compile("Busca|hipertex|prueba", 2))  # para el cliente: un taller que no esté buscando personal
    g.toca(sin_personal if sin_personal.count() else ficha, despues=0.6)
    pg.wait_for_load_state("networkidle")
    g.sub("Entra a la ficha y escríbele\npor WhatsApp al toque")
    g.espera(2.0)
    g.baja(500, 6)
    g.espera(2.2)
    g.fin()


def video_maquinista(g):
    pg = g.pg
    tour_y_registro(g, "maquinista")
    bienvenida(g, "personal", "Elige «Soy maquinista, muestrista\nu otro oficio» y pon tu nombre", "Luis Quispe")
    g.sub("Estos talleres buscan personal\nahora mismo")
    g.espera(2.4)
    g.baja(800, 8)
    g.espera(1.0)
    ficha = pg.locator("main a[href^='/talleres/'][href$='/']:not([href='/talleres/'])")
    g.toca(ficha.first, despues=0.6)
    pg.wait_for_load_state("networkidle")
    g.sub("Mira qué buscan, en qué zona\ny escríbeles por WhatsApp")
    g.espera(2.0)
    g.baja(500, 6)
    g.espera(2.0)
    pg.goto(B + "/mi-ficha/", wait_until="networkidle")
    g.sub("Completa tu perfil: tu oficio y zona.\nLos talleres te encuentran")
    g.espera(2.0)
    g.baja(900, 8)
    g.espera(1.6)
    g.fin()


VIDEOS = {
    "taller": ("¿Tienes un taller?", "Así consigues clientes\nen ChambaTex", video_taller,
               "Pedidos reales de clientes\ncada semana. Gratis."),
    "cliente": ("¿Tienes una marca\no buscas taller?", "Así lo encuentras\nen ChambaTex", video_cliente,
                "Publica tu pedido gratis\ny los talleres te escriben."),
    "maquinista": ("¿Eres maquinista\no muestrista?", "Así consigues chamba\nen ChambaTex", video_maquinista,
                   "Talleres que buscan personal,\ncon WhatsApp. Gratis."),
}


OCULTAR = ("from avisos.models import Aviso;from directorio.models import Perfil;import json;"
           "A=list(Aviso.objects.filter(titulo__startswith='QA ').values_list('pk','estado'));"
           "from django.db.models import Q;from sitio.models import Configuracion;c=Configuracion.actual();W=c.whatsapp_soporte;"
           "c.whatsapp_soporte=W or '959308144';c.save();"
           "P=list(Perfil.objects.filter(Q(nombre__icontains=' QA')|Q(nombre__startswith='Taller Prueba')).values_list('pk','activo'));"
           "open(r'{f}','w').write(json.dumps({{'A':A,'P':P,'W':W}}));"
           "Aviso.objects.filter(pk__in=[x[0] for x in A]).update(estado='pausado');"
           "Perfil.objects.filter(pk__in=[x[0] for x in P]).update(activo=False);print(len(A),len(P))")
RESTAURAR = ("from avisos.models import Aviso;from directorio.models import Perfil;import json;"
             "d=json.load(open(r'{f}'));"
             "[Aviso.objects.filter(pk=k).update(estado=e) for k,e in d['A']];"
             "[Perfil.objects.filter(pk=k).update(activo=v) for k,v in d['P']];"
             "print('restaurados',len(d['A']),len(d['P']))")


def grabar(perfil):
    """Graba con el screencast de Chrome (CDP) en píxeles reales del celular (780x1688), no a 390 px."""
    carpeta = TMP / perfil
    shutil.rmtree(carpeta, ignore_errors=True)
    carpeta.mkdir(parents=True)
    cuadros = []
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True,
                            has_touch=False, locale="es-PE", color_scheme="light")
        ctx.add_init_script(TOQUE)
        pg = ctx.new_page()
        cdp = ctx.new_cdp_session(pg)
        g = Guion(pg)

        def cuadro(params):
            cuadros.append((time.monotonic() - g.t0, params["data"]))
            try:
                cdp.send("Page.screencastFrameAck", {"sessionId": params["sessionId"]})
            except Exception:
                pass
        cdp.on("Page.screencastFrame", cuadro)
        cdp.send("Page.startScreencast", {"format": "jpeg", "quality": 92, "maxWidth": 780, "maxHeight": 1688})
        try:
            VIDEOS[perfil][2](g)
            g.espera(0.6)
        finally:
            try:
                cdp.send("Page.stopScreencast")
            except Exception:
                pass
            ctx.close()
            b.close()
    import base64
    lineas = ["ffconcat version 1.0"]
    for i, (t, data) in enumerate(cuadros):
        f = carpeta / f"c{i:05d}.jpg"
        f.write_bytes(base64.b64decode(data))
        dur = (cuadros[i + 1][0] - t) if i + 1 < len(cuadros) else 0.6
        lineas += [f"file '{f.as_posix()}'", f"duration {max(dur, 0.001):.3f}"]
    lineas.append(f"file '{(carpeta / f'c{len(cuadros) - 1:05d}.jpg').as_posix()}'")
    lista = carpeta / "cuadros.txt"
    lista.write_text("\n".join(lineas) + "\n", encoding="utf-8")
    (TMP / f"{perfil}.json").write_text(json.dumps(g.subs, ensure_ascii=False, indent=1), encoding="utf-8")
    t_primero = cuadros[0][0] if cuadros else 0.0
    print(f"  {len(cuadros)} cuadros, primero en {t_primero:.2f} s")
    return lista, g.subs, t_primero


def txt(nombre, texto):
    f = TMP / f"{nombre}.txt"
    f.write_text(texto, encoding="utf-8", newline=chr(10))
    return str(f).replace("\\", "/").replace(":", "\\:")


def ff(*args):
    r = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *args], capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(r.stderr[-2000:])


AZUL, AMBAR = "0x27357F", "0xF0B34A"  # council 08-12-2026: colores del diseño Denim de la web


def tarjeta(nombre, linea1, linea2, segundos, final=False, lema=""):
    """Portada o cierre 1080x1920. `lema`: el eslogan, al pie del cierre (Percy 01-12-2026).
    Cada línea se centra por separado (drawtext alinea un bloque de varias líneas a la izquierda y se veía descuadrado)."""
    salida = TMP / f"{nombre}.mp4"

    def lineas(clave, texto, tam, color, y0, paso, fuente=FUENTE):
        return "".join(f"drawtext=fontfile='{fuente}':textfile='{txt(f'{nombre}_{clave}{k}', linea)}':fontsize={tam}:"
                       f"fontcolor={color}:x=(w-text_w)/2:y={y0 + k * paso},"
                       for k, linea in enumerate(texto.split(chr(10))))
    n1 = linea1.count(chr(10)) + 1
    t3 = txt(nombre + "_3", URL_PUBLICA if final else "Mira cómo, paso a paso")
    filtro = (lineas("1_", linea1, 92, "white", 560, 112)
              + lineas("2_", linea2, 72, AMBAR, 560 + 112 * n1 + 70, 90)
              # council 08-12-2026: la URL en píldora ámbar (como los botones de la web); el «paso a paso» sin caja
              + (f"drawtext=fontfile='{FUENTE}':textfile='{t3}':fontsize=76:fontcolor=0x1B1E29:box=1:boxcolor={AMBAR}:"
                 f"boxborderw=30:x=(w-text_w)/2:y=1320," if final else
                 f"drawtext=fontfile='{FUENTE_N}':textfile='{t3}':fontsize=50:fontcolor=white@0.8:x=(w-text_w)/2:y=1330,")
              + f"drawtext=fontfile='{FUENTE}':text='ChambaTex':fontsize=58:fontcolor=white@0.85:x=(w-text_w)/2:y=200,"
              + (lineas("lema", lema, 66, "white", 1530, 84) if lema else "")
              # la portada entra sin fundido (el primer cuadro ya engancha); el cierre sí entra suave
              + (f"fade=t=in:st=0:d=0.4," if final else "") + f"fade=t=out:st={segundos - 0.4}:d=0.4")
    ff("-f", "lavfi", "-i", f"color=c={AZUL}:s=1080x1920:d={segundos}:r=30", "-vf", filtro,
       "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", "30", str(salida))
    return salida


def armar(perfil, crudo, subs, t_primero=0.0):
    titulo, subtitulo, _, cierre = VIDEOS[perfil]
    subs = [[a - t_primero, b_ - t_primero, x] for a, b_, x in subs]  # el video empieza en el primer cuadro
    inicio = max(0.0, subs[0][0] - 0.3)  # se corta la página en blanco del arranque
    fin = subs[-1][1] + 0.3
    alto = 1560
    ancho = round(alto * 390 / 844 / 2) * 2
    partes = []
    for i, (a, b_, texto) in enumerate(subs):
        f = txt(f"{perfil}_s{i}", texto)
        partes.append(f"drawtext=fontfile='{FUENTE}':textfile='{f}':fontsize=54:fontcolor=white:line_spacing=4:"
                      f"x=(w-text_w)/2:y=110:enable='between(t,{a - inicio:.2f},{b_ - inicio:.2f})'")
    filtro = (f"[0:v]trim=start={inicio:.2f}:end={fin:.2f},setpts=PTS-STARTPTS,fps=30,scale={ancho}:{alto}:flags=lanczos[cel];"
              f"color=c={AZUL}:s=1080x1920:r=30[fondo];"
              f"[fondo][cel]overlay=x=(W-w)/2:y=330:shortest=1,"
              f"drawbox=x=(iw-{ancho})/2-6:y=324:w={ancho + 12}:h={alto + 12}:color=white@0.25:t=6,"
              + ",".join(partes) + "[v]")
    cuerpo = TMP / f"{perfil}_cuerpo.mp4"
    ff("-f", "concat", "-safe", "0", "-i", str(crudo), "-filter_complex", filtro, "-map", "[v]", "-c:v", "libx264", "-pix_fmt", "yuv420p",
       "-crf", "20", "-r", "30", str(cuerpo))
    intro = tarjeta(f"{perfil}_intro", titulo, subtitulo, 3.0)
    outro = tarjeta(f"{perfil}_outro", "Crea tu cuenta gratis", cierre, 4.0, final=True)
    lista = TMP / f"{perfil}_lista.txt"
    lista.write_text("".join(f"file '{p.as_posix()}'\n" for p in (intro, cuerpo, outro)), encoding="utf-8")
    final = OUT / f"chambatex_{perfil}.mp4"
    ff("-f", "concat", "-safe", "0", "-i", str(lista), "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "21",
       "-movflags", "+faststart", str(final))
    return final


def main():
    perfiles = sys.argv[1:] or list(VIDEOS)
    print("limpieza previa", limpiar())
    TMP.mkdir(parents=True, exist_ok=True)
    estado = TMP / "ocultos.json"
    print("QA ocultos mientras se graba:", shell(OCULTAR.format(f=estado)))
    try:
        for perfil in perfiles:
            crudo, subs, t_primero = grabar(perfil)
            final = armar(perfil, crudo, subs, t_primero)
            print(perfil, "->", final, f"{subs[-1][1] - subs[0][0] + 7:.0f} s aprox.")
    finally:
        print(shell(RESTAURAR.format(f=estado)))
        print("limpieza final", limpiar())


if __name__ == "__main__":
    main()
