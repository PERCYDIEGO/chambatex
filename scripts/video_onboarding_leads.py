"""Videos de onboarding (Percy 28/29-11-2026): los 4 caminos para encontrar y escribir por WhatsApp.
    1. cliente_taller   taller encuentra un cliente (pedido) y le escribe
    2. chamba           maquinista encuentra un taller que busca personal y postula
    3. busca_taller     cliente/marca encuentra un taller y le escribe
    4. busca_personal   taller encuentra un maquinista y le ofrece trabajo
Reutiliza el generador de scripts/videos_onboarding.py (grabación en celular + subtítulos).
    python scripts\\video_onboarding_leads.py [perfil ...]      (servidor local en :8101)
Entra con cuentas de prueba 9550001 95-98 que se borran al final. WhatsApp NO se abre de verdad: se muestra la
secuencia completa con una pantalla de ejemplo SIN número (abre WhatsApp → se escribe el mensaje → se envía).
Salida: datos/videos/chambatex_<perfil>.mp4"""
import json
import sys
from pathlib import Path
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent))
import videos_onboarding as vo  # noqa: E402

vo.CEL.update({"cliente_taller": "955000195", "chamba": "955000196", "busca_taller": "955000197",
               "busca_personal": "955000198"})
CLAVE = "Gamarra2026x"

PREPARAR = """
from cuentas.models import Usuario
from directorio.models import Perfil, Zona, Especialidad, Prenda
from django.contrib.sessions.backends.db import SessionStore
from django.contrib.auth import SESSION_KEY, BACKEND_SESSION_KEY, HASH_SESSION_KEY
def cuenta(cel, nombre, rol):
    u = Usuario.objects.create_user(cel, nombre, password='{clave}')
    u.rol, u.celular_verificado = rol, True
    u.save()
    s = SessionStore(); s[SESSION_KEY] = str(u.pk); s[BACKEND_SESSION_KEY] = 'django.contrib.auth.backends.ModelBackend'
    s[HASH_SESSION_KEY] = u.get_session_auth_hash(); s.create()
    return u, s.session_key
zona = Zona.objects.filter(nombre__icontains='Victoria').first() or Zona.objects.first()
u, k1 = cuenta('{c1}', 'Confecciones Rosa', 'taller')
p = Perfil.objects.create(tipo='taller', nombre='Confecciones Rosa', dueno=u, zona=zona, verificado=True,
                          descripcion='Taller de polos y buzos en algodón. Entregas a tiempo.')
p.prendas.set(Prenda.objects.filter(slug__in=['polos', 'buzos']))
u2, k2 = cuenta('{c2}', 'Luis Quispe', 'maquinista')
Perfil.objects.create(tipo='maquinista', nombre='Luis Quispe', dueno=u2, zona=zona, verificado=True,
                      especialidad=Especialidad.objects.filter(slug='remalladora').first())
u3, k3 = cuenta('{c3}', 'María Torres', 'cliente')
u4, k4 = cuenta('{c4}', 'Taller Lucho', 'taller')
p4 = Perfil.objects.create(tipo='taller', nombre='Taller Lucho', dueno=u4, zona=zona, verificado=True,
                           descripcion='Taller de jeans. Buscamos remalladoras y rectistas.')
print('SESIONES', k1, k2, k3, k4)
"""

# Percy 29-11-2026: «no te saltes la parte donde le das click a WhatsApp, luego te manda a WhatsApp y luego le
# escribes». Secuencia: «Abriendo WhatsApp…» → chat vacío → el mensaje se escribe solo → se envía (✓✓).
# Sin tiempo muerto: todo dura ~4 s y el video sigue.
PANTALLA_WA = """<!doctype html><html lang=es><meta name=viewport content="width=device-width,initial-scale=1">
<style>body{margin:0;font:16px system-ui;background:#0b141a;color:#e9edef;display:flex;flex-direction:column;height:100vh}
#abre{position:fixed;inset:0;background:#0b141a;display:flex;flex-direction:column;align-items:center;justify-content:center;
  gap:14px;z-index:9;transition:opacity .25s}
#abre .logo{width:84px;height:84px;border-radius:50%;background:#25d366;display:grid;place-items:center;font-size:44px;
  animation:latido .8s ease-in-out infinite}
@keyframes latido{50%{transform:scale(1.08)}}
#abre p{margin:0;color:#8696a0}
header{background:#202c33;padding:14px 16px;display:flex;align-items:center;gap:12px}
.av{width:40px;height:40px;border-radius:50%;background:#2a3942;display:grid;place-items:center;font-size:20px}
main{flex:1;padding:16px;display:flex;flex-direction:column;gap:12px;justify-content:flex-end}
.nota{background:#182229;color:#8696a0;font-size:13px;text-align:center;border-radius:8px;padding:8px;margin:0 auto auto;max-width:300px}
.burbuja{align-self:flex-end;max-width:82%;background:#005c4b;border-radius:10px 2px 10px 10px;padding:8px 10px 6px;
  line-height:1.35;transform:translateY(30px) scale(.9);opacity:0;transition:transform .35s ease,opacity .35s ease}
.burbuja.ya{transform:none;opacity:1}
.meta{display:block;text-align:right;font-size:11px;color:#a8c7bf;margin-top:2px}
.chek{color:#53bdeb;font-weight:700}
footer{background:#202c33;padding:10px;display:flex;gap:8px;align-items:flex-end}
.caja{flex:1;background:#2a3942;border-radius:20px;padding:10px 14px;line-height:1.35;min-height:22px}
.caja.vacia{color:#8696a0}
.caja.escribe::after{content:'|';margin-left:1px;color:#00a884;animation:parpadeo .8s steps(1) infinite}
@keyframes parpadeo{50%{opacity:0}}
.env{width:44px;height:44px;border-radius:50%;background:#00a884;display:grid;place-items:center;font-size:20px;transition:transform .15s}
.env.toca{transform:scale(1.25)}</style>
<div id=abre><div class=logo>💬</div><p>Abriendo WhatsApp…</p></div>
<header><div class=av>👤</div><div><b>__QUIEN__</b><div style="font-size:12px;color:#8696a0">en línea</div></div></header>
<main><div class=nota>🔒 El número nunca se ve en ChambaTex: WhatsApp se abre directo con el chat.</div>
<div class=burbuja id=b></div></main>
<footer><div class="caja vacia" id=c>Mensaje</div><div class=env id=e>➤</div></footer>
<script>
var T=__TEXTO__, c=document.getElementById('c'), b=document.getElementById('b'), e=document.getElementById('e');
setTimeout(function(){document.getElementById('abre').style.opacity=0},800);
setTimeout(function(){document.getElementById('abre').remove();c.textContent='';c.className='caja escribe';
  var i=0, paso=Math.max(1,Math.ceil(T.length/45));            // ~1,8 s escribiendo, sea largo o corto
  var t=setInterval(function(){i+=paso;c.textContent=T.slice(0,i);
    if(i>=T.length){clearInterval(t);
      setTimeout(function(){e.classList.add('toca')},250);
      setTimeout(function(){e.classList.remove('toca');b.innerHTML='';b.appendChild(document.createTextNode(T));
        var m=document.createElement('span');m.className='meta';m.innerHTML='ahora <span class=chek>✓✓</span>';b.appendChild(m);
        b.classList.add('ya');c.textContent='Mensaje';c.className='caja vacia'},450);}
  },40);
},1050);
</script></html>"""
DURA_WA = 4.4  # segundos que tarda la secuencia de arriba completa


def pantalla_wa(quien, texto):
    return (PANTALLA_WA.replace("__QUIEN__", quien.replace("<", "&lt;"))
            .replace("__TEXTO__", json.dumps(texto).replace("</", "<\\/")))


def _sesiones():
    salida = vo.shell(PREPARAR.format(clave=CLAVE, c1=vo.CEL["cliente_taller"], c2=vo.CEL["chamba"],
                                      c3=vo.CEL["busca_taller"], c4=vo.CEL["busca_personal"]))
    linea = next(x for x in salida.splitlines() if x.startswith("SESIONES"))
    return dict(zip(("cliente_taller", "chamba", "busca_taller", "busca_personal"), linea.split()[1:]))


SESIONES = {}


def _entrar(g, perfil, quien):
    """Entra con la cuenta de prueba (cookie de sesión) y prepara la pantalla de WhatsApp de ejemplo."""
    ctx = g.pg.context
    ctx.add_cookies([{"name": "sessionid", "value": SESIONES[perfil], "url": vo.B}])
    ctx.add_init_script("try{localStorage.setItem('chambatex-onboarding-activo','0')}catch(e){}")

    def responder(route, destino):
        q = parse_qs(urlparse(destino).query)
        texto = (q.get("text") or ["Hola, vi tu aviso en ChambaTex."])[0]
        route.fulfill(status=200, content_type="text/html; charset=utf-8", body=pantalla_wa(quien, texto))
    for patron in ("https://wa.me/**", "https://api.whatsapp.com/**", "https://web.whatsapp.com/**"):
        ctx.route(patron, lambda r: responder(r, r.request.url))

    def contactar(route):
        # Playwright no intercepta el destino de una redirección: se pide sin seguirla y se muestra el ejemplo
        resp = route.fetch(max_redirects=0)
        destino = resp.headers.get("location", "")
        if "wa.me" in destino or "whatsapp.com" in destino:
            responder(route, destino)
        else:
            route.fulfill(response=resp)
    ctx.route(vo.B + "/contactar/**", contactar)
    ctx.route("https://*.facebook.com/**", lambda r: r.fulfill(
        status=200, content_type="text/html", body="<h2 style='font:20px system-ui;padding:24px'>Publicación original</h2>"))


def _sin_pestana_nueva(pg):
    pg.evaluate("document.querySelectorAll('form[target],a[target]').forEach(e=>e.removeAttribute('target'))")


def _whatsapp(g, boton, texto_boton, final):
    """Toca el botón → «Abriendo WhatsApp…» → se escribe el mensaje → se envía. Nada se salta."""
    pg = g.pg
    _sin_pestana_nueva(pg)
    g.sub(f"Toca «{texto_boton}»")
    g.espera(1.3)
    g.toca(boton, despues=0.2)
    pg.wait_for_load_state("domcontentloaded")
    g.sub("Te lleva a WhatsApp: el mensaje\nya va escrito y solo lo envías")
    g.espera(DURA_WA)
    g.sub(final)
    g.espera(1.6)


def _primera_ficha_con_whatsapp(g, ruta, texto_boton="", intentos=10):
    """Abre fichas del listado hasta dar con una que tenga botón de WhatsApp."""
    pg = g.pg
    # nunca la marca Hipertex (ChambaTex es neutral) ni fichas de prueba
    enlaces = pg.eval_on_selector_all(f"main a[href^='/{ruta}/'][href$='/']",
                                      "els=>[...new Set(els.filter(e=>!/hipertex|\bqa\b|prueba|confecciones rosa|taller lucho|luis quispe/i.test("
                                      "(e.closest('article,li,.card')||e).innerText)).map(e=>e.getAttribute('href')))]")
    enlaces = [e for e in enlaces if e.count("/") == 3][:intentos]
    for i, href in enumerate(enlaces):
        if i == 0:
            g.toca(f"main a[href='{href}']", despues=0.6)
        else:
            pg.goto(vo.B + href, wait_until="networkidle")
        pg.wait_for_load_state("networkidle")
        boton = pg.locator("form[action*='/contactar/'] button.btn-wa:visible")
        if texto_boton:
            boton = boton.filter(has_text=texto_boton)
        if boton.count():
            return boton.first
    return None


def video_cliente_taller(g):
    pg = g.pg
    _entrar(g, "cliente_taller", "Cliente que busca taller")
    pg.goto(vo.B + "/", wait_until="networkidle")
    g.sub("¿Tienes taller? Entra con tu cuenta\n(gratis, solo tu celular)")
    g.espera(2.4)
    g.toca("nav.bottom a[href^='/avisos/']", despues=0.8)
    pg.goto(vo.B + "/avisos/?tipo=taller", wait_until="networkidle")
    g.sub("En «Avisos» → «Clientes» están los pedidos\nreales: prenda, cantidad y zona")
    g.espera(2.4)
    # solo pedidos que se pueden escribir por WhatsApp (no los que solo traen «Ver publicación»)
    idx = pg.evaluate("""() => [...document.querySelectorAll('li.pedido')].findIndex(li =>
        [...li.querySelectorAll('form')].some(f => /\\/contactar\\/pedido\\/\\d+\\/$/.test(f.getAttribute('action')||'')))""")
    pedido = pg.locator("li.pedido").nth(max(idx, 0))
    pedido.scroll_into_view_if_needed()
    pg.mouse.wheel(0, 120)
    g.sub("Elige uno que te sirva:\nmira qué necesita y desde cuándo")
    g.espera(3.0)
    boton = pedido.locator("form:not([action*='publicacion']):not([action*='invitar'])[action*='/contactar/pedido/'] button").first
    if boton.count():
        _whatsapp(g, boton, "Escribirle", "¡Listo! Le escribiste directo,\nsin intermediarios")
    g.fin()


def video_chamba(g):
    pg = g.pg
    _entrar(g, "chamba", "Taller que busca personal")
    pg.goto(vo.B + "/", wait_until="networkidle")
    g.sub("¿Eres maquinista? En la portada está\nel mural «Se necesita»")
    g.espera(1.6)
    mural = pg.locator("li.cartel a").first
    mural.scroll_into_view_if_needed()
    pg.mouse.wheel(0, -60)
    g.espera(2.2)
    g.sub("Toca el aviso que te interesa:\noficio y zona a la vista")
    g.toca(mural, despues=0.6)
    pg.wait_for_load_state("networkidle")
    g.espera(1.0)
    g.sub("Se abre el aviso del taller: qué busca,\ncuánto paga y la publicación original")
    g.espera(3.2)
    g.baja(260, 4)
    g.espera(1.2)
    boton = pg.locator("form[action*='/contactar/'] button.btn-wa:visible").first
    if boton.count():
        _whatsapp(g, boton, "Postular por WhatsApp", "¡Listo! Ya postulaste.\nCompleta tu ficha para que te llamen más")
    g.fin()


def _ocultar_fichas_de_prueba():
    """Las fichas de las cuentas de prueba no deben salir en los listados que se graban."""
    vo.shell("from directorio.models import Perfil;"
             f"Perfil.objects.filter(dueno__celular__in={list(vo.CEL.values())!r}).update(activo=False)")


def video_busca_taller(g):
    pg = g.pg
    _ocultar_fichas_de_prueba()
    _entrar(g, "busca_taller", "Taller de confección")
    pg.goto(vo.B + "/", wait_until="networkidle")
    g.sub("¿Tienes una marca o buscas taller?\nEntra a «Buscar»")
    g.espera(2.2)
    g.toca("nav.bottom a[href^='/talleres/']", despues=0.6)
    pg.goto(vo.B + "/talleres/", wait_until="networkidle")
    g.sub("Talleres reales de Gamarra y Lima,\ncon zona, prendas y fotos")
    g.espera(2.0)
    g.baja(700, 7)
    g.espera(1.0)
    g.sub("Entra a la ficha del que te guste:\nqué hace y dónde está")
    boton = _primera_ficha_con_whatsapp(g, "talleres", "Escribir por WhatsApp")
    g.espera(2.4)
    if boton:
        boton.scroll_into_view_if_needed()
        _whatsapp(g, boton, "Escribir por WhatsApp", "¡Listo! Cotiza directo con el taller,\nsin intermediarios")
    g.fin()


def video_busca_personal(g):
    pg = g.pg
    _ocultar_fichas_de_prueba()
    _entrar(g, "busca_personal", "Maquinista")
    pg.goto(vo.B + "/", wait_until="networkidle")
    g.sub("¿Tu taller busca personal?\nEntra a «Buscar» → «Personal»")
    g.espera(2.2)
    pg.goto(vo.B + "/maquinistas/", wait_until="networkidle")
    g.sub("Maquinistas y muestristas con su oficio,\nzona y experiencia")
    g.espera(2.0)
    g.baja(700, 7)
    g.espera(1.0)
    g.sub("Entra a su perfil y mira\nqué sabe hacer")
    boton = _primera_ficha_con_whatsapp(g, "maquinistas", "Ofrecerle trabajo")
    g.espera(2.4)
    if boton:
        boton.scroll_into_view_if_needed()
        _whatsapp(g, boton, "Ofrecerle trabajo", "¡Listo! Le ofreciste la chamba\ndirecto por WhatsApp")
    g.fin()


vo.VIDEOS.update({
    "cliente_taller": ("¿Tienes un taller?", "Así encuentras clientes\ny les escribes", video_cliente_taller,
                       "Pedidos reales de clientes\ncada día. Gratis."),
    "chamba": ("¿Eres maquinista?", "Así encuentras un taller\nque busca personal", video_chamba,
               "Avisos de talleres que buscan\npersonal cada día. Gratis."),
    "busca_taller": ("¿Tienes una marca?", "Así encuentras un taller\ny le escribes", video_busca_taller,
                     "Talleres reales de Gamarra\ny Lima. Gratis."),
    "busca_personal": ("¿Tu taller busca personal?", "Así encuentras maquinistas\ny les ofreces chamba",
                       video_busca_personal, "Maquinistas y muestristas\ncon su oficio. Gratis."),
})
PERFILES = ["cliente_taller", "chamba", "busca_taller", "busca_personal"]


def main():
    perfiles = sys.argv[1:] or PERFILES
    print("limpieza previa", vo.limpiar())
    vo.TMP.mkdir(parents=True, exist_ok=True)
    SESIONES.update(_sesiones())
    estado = vo.TMP / "ocultos_leads.json"
    print("QA ocultos mientras se graba:", vo.shell(vo.OCULTAR.format(f=estado)))
    extra = vo.TMP / "ocultos_extra.json"  # fichas «QA …» y la de Hipertex (ChambaTex no muestra esa marca)
    print("extra ocultos:", vo.shell(
        "from directorio.models import Perfil;from django.db.models import Q;import json;"
        "P=list(Perfil.objects.filter(Q(nombre__istartswith='QA ')|Q(nombre__icontains='hipertex'),activo=True).values_list('pk',flat=True));"
        f"open(r'{extra}','w').write(json.dumps(P));Perfil.objects.filter(pk__in=P).update(activo=False);print(len(P))"))
    try:
        for perfil in perfiles:
            crudo, subs, t0 = vo.grabar(perfil)
            final = vo.armar(perfil, crudo, subs, t0)
            print(perfil, "->", final)
    finally:
        print(vo.shell(vo.RESTAURAR.format(f=estado)))
        print("extra restaurados:", vo.shell(
            "from directorio.models import Perfil;import json;"
            f"P=json.load(open(r'{extra}'));print(Perfil.objects.filter(pk__in=P).update(activo=True))"))
        print("limpieza final", vo.limpiar())


if __name__ == "__main__":
    main()
