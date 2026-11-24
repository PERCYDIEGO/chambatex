"""Council móvil (UI, UX, a11y/QA) 18-11-2026: correcciones para celular."""
import shutil
from pathlib import Path

R = Path(__file__).resolve().parents[1]


def sub(nombre, a, b, veces=1):
    p = R / nombre
    bak = p.with_name(p.name + ".bak.20261118")
    if not bak.exists():
        shutil.copy2(p, bak)
    s = p.read_text(encoding="utf-8")
    assert a in s, (nombre, a[:90])
    p.write_text(s.replace(a, b, veces), encoding="utf-8")


# ---------------------------------------------------------------- 1) formulario de la ficha en orden y en 2 partes
sub("directorio/forms.py", '''    def __init__(self, *args, tipo, **kwargs):
        super().__init__(*args, **kwargs)
        for campo in list(self.fields):
            if campo not in CAMPOS_POR_TIPO[tipo]:
                del self.fields[campo]''', '''    # Council móvil 18-11-2026: lo mínimo arriba; el resto se abre en «Completa tu ficha».
    BASICOS = ("avatar", "nombre", "zona", "especialidad", "servicios", "rubros", "prendas")

    def __init__(self, *args, tipo, **kwargs):
        super().__init__(*args, **kwargs)
        for campo in list(self.fields):
            if campo not in CAMPOS_POR_TIPO[tipo]:
                del self.fields[campo]
        # antes salían en orden alfabético (Meta.fields usa sorted): «Años de experiencia» primero, Zona al final
        self.order_fields(CAMPOS_POR_TIPO[tipo])
        if "zona" in self.fields:
            self.fields["zona"].empty_label = "Elige tu distrito"
        if "especialidad" in self.fields:
            self.fields["especialidad"].empty_label = "Elige lo que haces"
        textos = {"descripcion": ("¿Qué haces mejor?", "Ej.: polos en algodón, remalle fino, entregas a tiempo."),
                  "capacidad_semana": ("¿Cuántas prendas sacas a la semana?", ""),
                  "pedido_minimo": ("¿Desde cuántas prendas aceptas un pedido?", ""),
                  "anios_experiencia": ("¿Cuántos años tienes en el rubro?", "")}
        for campo, (etiqueta, ayuda) in textos.items():
            if campo in self.fields:
                self.fields[campo].label = etiqueta
                if ayuda:
                    self.fields[campo].widget.attrs.setdefault("placeholder", ayuda)
        for campo in ("capacidad_semana", "pedido_minimo", "anios_experiencia"):
            if campo in self.fields:  # teclado de solo números en el celular
                self.fields[campo].widget.attrs.update({"inputmode": "numeric", "pattern": "[0-9]*"})

    def basicos(self):
        return [self[c] for c in self.fields if c in self.BASICOS and c != "avatar"]

    def extras(self):
        return [self[c] for c in self.fields if c not in self.BASICOS]''')

sub("templates/directorio/mi_ficha.html",
    '''    {% for campo in form %}{% if campo.name != "avatar" %}{% include "includes/campo.html" %}{% endif %}{% endfor %}
    <div class="field">
      <label for="fotos">Fotos del taller o de tu trabajo <span class="muted small">(hasta 6)</span></label>
      <input type="file" id="fotos" name="fotos" accept="image/*" multiple>
      <span class="hint">Les quitamos la ubicación y otros datos ocultos antes de publicarlas.</span>
    </div>
    <button class="btn btn-primary btn-block" type="submit">Guardar ficha</button>''',
    '''    {% for campo in form.basicos %}{% include "includes/campo.html" %}{% endfor %}
    <details class="mas-datos" {% if perfil or form.errors %}open{% endif %}>
      <summary class="btn btn-block"><i class="ph ph-plus-circle" aria-hidden="true"></i>Completa tu ficha (opcional)</summary>
      <p class="hint" style="margin:8px 0 4px">Mientras más datos, más te escriben. Puedes llenarlo después.</p>
      {% for campo in form.extras %}{% include "includes/campo.html" %}{% endfor %}
      <div class="field">
        <span class="field-label">Fotos del taller o de tu trabajo <span class="muted small">(hasta 6)</span></span>
        <input class="sr-only" type="file" id="fotos" name="fotos" accept="image/*" multiple aria-describedby="fotos-hint">
        <label class="btn" for="fotos"><i class="ph ph-images" aria-hidden="true"></i>Subir fotos</label>
        <span class="hint" id="fotos-hint">Les quitamos la ubicación y otros datos ocultos antes de publicarlas.</span>
        <span class="small" aria-live="polite" id="fotos-estado"></span>
      </div>
    </details>
    <button class="btn btn-primary btn-block" type="submit"><i class="ph ph-check" aria-hidden="true"></i>{% if perfil %}Guardar cambios{% else %}Guardar y publicar mi ficha{% endif %}</button>''')

# ---------------------------------------------------------------- 2) registro: textos honestos sin SMS, código grande
sub("templates/cuentas/entrar.html",
    '''<p>Te mandamos un código por SMS. Sin contraseñas.</p>''',
    '''<p>{% if modo_prueba %}Te damos un código de 6 números para entrar. Sin contraseñas.{% else %}Te mandamos un código por SMS. Sin contraseñas.{% endif %}</p>''')
sub("templates/cuentas/entrar.html",
    '''<button class="btn btn-primary btn-block" type="submit">Enviarme el código</button>''',
    '''<button class="btn btn-primary btn-block" type="submit">{% if modo_prueba %}Darme el código{% else %}Enviarme el código{% endif %}</button>''')
sub("templates/cuentas/codigo.html",
    '''  {% if codigo_dev %}<div class="note info" style="margin-bottom:16px"><i class="ph ph-code" aria-hidden="true"></i><span>{% if modo_prueba %}Versión de prueba: aún no enviamos SMS. Tu código es <b>{{ codigo_dev }}</b>. Tu cuenta quedará como «celular sin verificar» hasta que activemos los SMS.{% else %}Modo desarrollo: tu código es <b>{{ codigo_dev }}</b>. En el servidor llega por SMS.{% endif %}</span></div>{% endif %}''',
    '''  {% if codigo_dev %}<div class="codigo-visible" role="status"><span>Tu código es</span><b>{{ codigo_dev }}</b>
    <span class="small muted">{% if modo_prueba %}Ya lo pusimos abajo: solo toca «Entrar».{% else %}Modo desarrollo: en el servidor llega por SMS.{% endif %}</span></div>{% endif %}''')
sub("templates/cuentas/codigo.html",
    '''    <details {% if form.nombre.value or form.nombre.errors %}open{% endif %}>
      <summary class="btn-link" style="display:flex;align-items:center">¿Es tu primera vez? Cuéntanos quién eres</summary>
      <div class="form" style="margin-top:12px">
        {% include "includes/campo.html" with campo=form.nombre %}
        {% include "includes/campo.html" with campo=form.rol %}
      </div>
    </details>
    <div class="field">
      <label class="check-line">''', '''    {# nombre y rol se piden después, en «Bienvenida» (council móvil: una sola tarea por pantalla) #}
    <div class="field">
      <label class="check-line check-grande">''')
sub("templates/cuentas/codigo.html",
    '''{% if modo_prueba %}Para el {{ celular|celular }}.{% else %}Lo mandamos por SMS al {{ celular|celular }}.{% endif %}''',
    '''{% if modo_prueba %}Para el {{ celular|celular }}.{% else %}Lo mandamos por SMS al {{ celular|celular }}.{% endif %}''')
# el campo del código ya viene lleno en modo prueba
sub("cuentas/views.py",
    '''    form = CodigoForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        ultimo = CodigoIngreso.objects.filter(celular=cel).order_by("-creado").first()''',
    '''    inicial = {"codigo": request.session.get("ingreso_codigo_dev")} if settings.MODO_PRUEBA else None
    form = CodigoForm(request.POST or None, initial=inicial)
    if request.method == "POST" and form.is_valid():
        ultimo = CodigoIngreso.objects.filter(celular=cel).order_by("-creado").first()''')

# ---------------------------------------------------------------- 3) ficha: menos ruido arriba, contacto honesto
sub("templates/directorio/ficha.html",
    '''        {% if not perfil.reclamado %}<span class="badge badge-warn"><i class="ph ph-question" aria-hidden="true"></i>Sin número aún</span>{% endif %}
''', '')
sub("templates/directorio/ficha.html", '''<i class="ph ph-megaphone" aria-hidden="true"></i> Visto en {{ perfil.anuncios_texto }}''',
    '''<i class="ph ph-megaphone" aria-hidden="true"></i> Publicó {{ perfil.anuncios_texto }}''')
sub("templates/directorio/ficha.html",
    '''          <a class="btn btn-primary btn-block" href="{% url 'cuentas:entrar' %}?next={{ request.path|urlencode }}">{% icono_whatsapp %}{% if perfil.tipo == "maquinista" %}Ofrecerle trabajo{% else %}Pedir cotización{% endif %}</a>
          <p class="small muted">Para ver el contacto entra con tu celular. Así cuidamos a todos de estafas.</p>''',
    '''          <a class="btn btn-primary btn-block" href="{% url 'cuentas:entrar' %}?next={{ request.path|urlencode }}"><i class="ph ph-sign-in" aria-hidden="true"></i>Entra para escribirle (30 s)</a>
          <p class="small muted">Con tu celular, sin contraseñas. Luego te abrimos su WhatsApp. Así cuidamos a todos de estafas.</p>''')

# ---------------------------------------------------------------- 4) portada: llamada a crear ficha
sub("templates/guia/inicio.html",
    '''  {% if total_fichas %}<p class="hub-cifras small muted">''',
    '''  <a class="btn btn-primary btn-block crea-ficha-cta" href="{% url 'directorio:mi_ficha' %}"><i class="ph ph-user-plus" aria-hidden="true"></i>¿Tienes taller o eres maquinista? Crea tu ficha gratis</a>
  {% if total_fichas %}<p class="hub-cifras small muted">''')
sub("templates/guia/inicio.html", '''<section class="hub-sect" aria-labelledby="t-como">''',
    '''<section class="hub-sect solo-escritorio" aria-labelledby="t-como">''')

# ---------------------------------------------------------------- 5) listados: pestaña vacía atenuada
sub("templates/directorio/explorar.html",
    '''  <a class="tab" href="/{{ r }}/{% if busqueda.q %}?q={{ busqueda.q|urlencode }}{% endif %}" {% if r == ruta %}aria-current="page"{% endif %}>''',
    '''  <a class="tab{% if not n %} tab-vacia{% endif %}" href="/{{ r }}/{% if busqueda.q %}?q={{ busqueda.q|urlencode }}{% endif %}" {% if r == ruta %}aria-current="page"{% endif %}>''')
sub("templates/directorio/explorar.html", '''<span class="count">{{ n }}</span></a>''',
    '''{% if n %}<span class="count">{{ n }}</span>{% else %}<span class="count">nuevo</span>{% endif %}</a>''')
sub("templates/directorio/explorar.html",
    '''<label><span>Qué buscas</span><input name="q" value="{{ busqueda.q }}"''',
    '''<label><span>Qué buscas</span><input type="search" enterkeyhint="search" name="q" value="{{ busqueda.q }}"''')

# ---------------------------------------------------------------- 6) aviso: tipo con botones grandes
sub("avisos/views.py", '''                   "pago": forms.TextInput(attrs={"placeholder": "Ej.: S/ 0.35 por prenda"})}''',
    '''                   "pago": forms.TextInput(attrs={"placeholder": "Ej.: S/ 0.35 por prenda"}),
                   "tipo": forms.RadioSelect}''')
sub("avisos/views.py", '''        self.fields["zona"].required = True''', '''        self.fields["zona"].required = True
        self.fields["zona"].empty_label = "Elige el distrito"''')

# ---------------------------------------------------------------- 7) JS: barra de abajo se esconde con el teclado; nombre de fotos
sub("static/js/chambatex.js", open(R / "static/js/chambatex.js", encoding="utf-8").read()[:0] or "\n", "\n", 0)  # no-op para el respaldo
js = (R / "static/js/chambatex.js")
js.write_text(js.read_text(encoding="utf-8") + '''
/* Council móvil 18-11-2026: con el teclado abierto la barra de abajo tapa el formulario (WebView de WhatsApp/FB). */
(function () {
  var campos = "input:not([type=checkbox]):not([type=radio]):not([type=file]),textarea,select";
  document.addEventListener("focusin", function (e) { if (e.target.matches && e.target.matches(campos)) document.body.classList.add("teclado"); });
  document.addEventListener("focusout", function () { setTimeout(function () {
    if (!document.activeElement || !document.activeElement.matches || !document.activeElement.matches(campos)) document.body.classList.remove("teclado");
  }, 50); });
  var fotos = document.getElementById("fotos"), estado = document.getElementById("fotos-estado");
  if (fotos && estado) fotos.addEventListener("change", function () {
    var n = fotos.files ? fotos.files.length : 0;
    estado.textContent = n ? n + (n === 1 ? " foto lista para subir" : " fotos listas para subir") : "";
  });
})();
''', encoding="utf-8")

# ---------------------------------------------------------------- 8) CSS celular
css = R / "static/css/chambatex.css"
css.write_text(css.read_text(encoding="utf-8") + '''
/* ===== Council móvil 18-11-2026 ===== */
.sr,.sr-only{position:absolute!important;width:1px!important;height:1px!important;padding:0!important;margin:-1px!important;overflow:hidden!important;clip:rect(0 0 0 0)!important;white-space:nowrap!important;border:0!important}
html,body{overflow-x:clip}
body.teclado .bottom{display:none}
@media(max-width:899px){body.teclado{padding-bottom:0}}
.codigo-visible{display:grid;justify-items:center;gap:4px;text-align:center;padding:16px;margin-bottom:16px;border-radius:var(--r-lg);background:var(--accent-soft);color:var(--accent-soft-fg)}
.codigo-visible b{font:800 34px/1.1 var(--f-head);letter-spacing:.18em;color:var(--text)}
.check-grande{min-height:48px;align-items:center;gap:12px}
.check-grande input{width:24px;height:24px;flex:none}
.mas-datos{margin:4px 0 8px}
.mas-datos>summary{list-style:none} .mas-datos>summary::-webkit-details-marker{display:none}
.mas-datos[open]>summary{margin-bottom:4px}
.crea-ficha-cta{margin-top:16px;white-space:normal;text-align:center;line-height:1.25;min-height:52px;padding:8px 16px}
.tab-vacia{opacity:.65}
.radios{display:grid;gap:8px}
.radios label{display:flex;align-items:center;gap:12px;min-height:52px;padding:0 14px;border:1px solid var(--border-strong);border-radius:var(--r-md);background:var(--surface);font-weight:600;cursor:pointer}
.radios label:has(input:checked){border-color:var(--accent);background:var(--accent-soft);color:var(--accent-soft-fg)}
.radios input{width:22px;height:22px;accent-color:var(--accent);margin:0;flex:none}
.bottom a{min-width:0;letter-spacing:-.01em;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
@media(max-width:599px){
  .solo-escritorio{display:none}
  /* listados: la primera tarjeta sube (antes empezaba a 530 px) */
  .hero .kicker,.hero>p{display:none}
  .hero{padding-top:12px}
  .hero h1{font-size:24px}
  .search .btn{width:100%}
  /* ficha: lo importante en la primera pantalla */
  .ficha-head h1{font-size:clamp(22px,6.2vw,26px)}
  .ficha-ident .av-lg{--s:60px}
  .ficha-sub{gap:6px 12px}
  .ficha-sub>span[aria-hidden="true"]{display:none}
  .ficha-fuentes .pill:not(:first-child){display:none}
  /* tarjetas más bajas: entran 3 por pantalla */
  .card{grid-template-columns:56px 1fr}
  .card .thumb{width:56px;height:56px}
  .card-title{display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
}
''', encoding="utf-8")
print("ok")
