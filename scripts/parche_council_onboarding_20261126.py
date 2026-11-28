"""26-11-2026 (claude) council UX/UI/a11y de los onboardings. Solo archivos que no tiene OpenCode en curso:
static/js/chambatex.js, static/css/chambatex.css, templates/cuentas/verificar_celular.html."""
import shutil
from pathlib import Path

R = Path(__file__).resolve().parents[1]


def parchar(rel, cambios):
    p = R / rel
    bak = p.with_name(p.name + ".bak.20261126council")
    if not bak.exists():
        shutil.copy2(p, bak)
    s = p.read_text(encoding="utf-8")
    for viejo, nuevo in cambios:
        assert s.count(viejo) == 1, f"{rel}: no encontré (o hay varios) {viejo[:70]!r}"
        s = s.replace(viejo, nuevo, 1)
    p.write_text(s, encoding="utf-8")
    print("ok", rel, len(cambios))


parchar("static/js/chambatex.js", [
    # pasos del capítulo «cuenta»: sin «Paso 1 ·» (chocaba con «Paso 3 de 3»), la página queda inerte con el
    # diálogo abierto (no se puede «tocar Entrar» ahora) y el paso 2 ya no señala Entrar
    ('{ para: "Paso 1 · Tu cuenta", titulo: "Entra y crea tu cuenta", texto: "Toca «Entrar» arriba y luego «Crear mi cuenta gratis». Solo pides tu celular y una clave.",',
     '{ para: "Crear mi cuenta", titulo: "Entra y crea tu cuenta", texto: "Arriba está «Entrar». Al cerrar esta guía, tócalo y elige «Crear mi cuenta gratis». Solo te pedimos tu celular y una clave.",'),
    ('{ para: "Paso 1 · Tu cuenta", titulo: "Elige qué haces", texto: "Busco trabajo, tengo taller, ofrezco servicio, tengo tienda, soy marca o cliente. Eso decide qué ves y qué avisos puedes publicar.", sel: \'[data-tour="entrar"]\', alt: \'[data-tour="publicar"]\' },',
     '{ para: "Crear mi cuenta", titulo: "Elige qué haces", texto: "Después te preguntamos: busco trabajo, tengo taller, doy un servicio, tengo tienda, soy marca o busco taller. Eso decide qué ves y qué avisos puedes publicar.", sel: null },'),
    ('{ para: "Paso 1 · Tu cuenta", titulo: "Después ves tu ficha y tus avisos",',
     '{ para: "Crear mi cuenta", titulo: "Después ves tu ficha y tus avisos",'),
    ('{ para: "Paso 2 · Buscar información", titulo: "Escribe lo que necesitas",',
     '{ para: "Buscar información", titulo: "Escribe lo que necesitas",'),
    ('{ para: "Paso 2 · Buscar información", titulo: "O entra por un atajo",',
     '{ para: "Buscar información", titulo: "O entra por un atajo",'),
    ('''  function visible(sel) {
    var lista = document.querySelectorAll(sel);''',
     '''  function visible(sel) {
    if (!sel) return null;
    var lista = document.querySelectorAll(sel);'''),
    # el foco no podía subir de 76 px: el botón Entrar del encabezado quedaba fuera y se resaltaba el banner
    ('''    var arriba = 76, abajo = 76;''',
     '''    var enCabecera = !!(el.closest && el.closest("header.top")) || r.top < 70;
    var arriba = enCabecera ? 4 : 76, abajo = 76;'''),
    ('''    if (derecha >= ancho + 48 || izquierda >= ancho + 48) {  // al costado libre, para no tapar lo que se señala''',
     '''    if (!enCabecera && (derecha >= ancho + 48 || izquierda >= ancho + 48)) {  // al costado libre, para no tapar lo que se señala'''),
    ('''      var y = r.top + window.pageYOffset - (movil ? 76 : (window.innerHeight - r.height) / 2);
      window.scrollTo({ top: Math.max(0, y), behavior: "auto" });''',
     '''      var fijo = objetivo.closest && objetivo.closest("header.top");
      if (!fijo) {  // lo que está en el encabezado fijo ya se ve: no se mueve la página
        var y = r.top + window.pageYOffset - (movil ? 76 : (window.innerHeight - r.height) / 2);
        window.scrollTo({ top: Math.max(0, y), behavior: "auto" });
      }'''),
    # la barra de avance marcaba 33 % siempre (también en «Paso 2 de 2»)
    ('''    num.textContent = "Paso " + (paso + 1) + " de " + lista.length;''',
     '''    num.textContent = "Paso " + (paso + 1) + " de " + lista.length;
    var barra = dialog.querySelector(".tour-linea i");
    if (barra) barra.style.width = Math.round((paso + 1) / lista.length * 100) + "%";'''),
    # Mostrar/Ocultar: el nombre accesible debe coincidir con el texto visible (WCAG 2.5.3)
    ('''    boton.textContent = "Mostrar";
    boton.setAttribute("aria-pressed", "false");
    boton.setAttribute("aria-label", "Mostrar contraseña");  // nombre fijo: el estado lo dice aria-pressed''',
     '''    boton.innerHTML = 'Mostrar<span class="sr-only"> contraseña</span>';  // lo que se ve = lo que se dice (WCAG 2.5.3)'''),
    ('''      boton.textContent = ver ? "Ocultar" : "Mostrar";
      boton.setAttribute("aria-pressed", ver ? "true" : "false");''',
     '''      boton.innerHTML = (ver ? "Ocultar" : "Mostrar") + '<span class="sr-only"> contraseña</span>';'''),
])

parchar("static/css/chambatex.css", [
    ('''.field [aria-invalid="true"]{border-color:var(--danger);border-width:2px}''',
     '''.field [aria-invalid="true"]{border-color:var(--danger);border-width:2px}
.field [aria-invalid="true"]:focus,.field [aria-invalid="true"]:focus-visible{border-color:var(--danger);outline-color:var(--danger)}'''),
    ('''.que-haces.con-error .que-haces-op{border-color:var(--danger,#B3261E)}''',
     '''/* council 26-11: un solo contorno rojo para el grupo (no 7 tarjetas rojas) y el error con su estilo */
.que-haces.con-error .que-haces-opciones{outline:2px solid var(--danger);outline-offset:4px;border-radius:var(--r-md)}
.que-haces > .error{display:flex;gap:6px;align-items:flex-start;color:var(--danger);font-weight:600;font-size:14px;margin:0 0 10px}
.que-haces > .error i{font-size:18px;flex:none;margin-top:1px}'''),
])

with open(R / "static/css/chambatex.css", "a", encoding="utf-8") as f:
    f.write('''
/* council onboarding 26-11-2026 (claude) */
#tour-chambatex .tour-titulo:focus{outline:none}  /* el foco va al título solo para el lector de pantalla */
.tour-cabecera{margin-bottom:4px}
.tour [hidden]{display:none!important}
.check-legal{align-items:flex-start}.check-legal input{margin-top:2px}
@media(min-width:900px){.form-page{margin-inline:auto;max-width:520px;padding-top:32px}}
.form-page .page-head{margin-bottom:20px}
.verificar-card{padding:16px;display:grid;grid-template-columns:1fr;gap:10px}
.verificar-card p{margin:0}
''')
print("ok css extra")
