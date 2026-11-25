/* ChambaTex · comportamiento mínimo. La web funciona sin JS; esto solo mejora. */
(function () {
  "use strict";
  var raiz = document.documentElement;
  var guardar = function (k, v) { try { localStorage.setItem(k, v); } catch (e) {} };

  /* tema claro / oscuro */
  function oscuroActivo() {
    var t = raiz.getAttribute("data-theme");
    return t === "dark" || (!t && matchMedia("(prefers-color-scheme: dark)").matches);
  }
  function pintarBoton() {
    var b = document.getElementById("tema");
    if (!b) return;
    var o = oscuroActivo();
    b.innerHTML = '<i class="ph ' + (o ? "ph-sun" : "ph-moon") + '" aria-hidden="true"></i>';
    b.setAttribute("aria-label", o ? "Usar tema claro" : "Usar tema oscuro");
  }

  document.addEventListener("click", function (e) {
    if (e.target.closest("#tema")) {
      var nuevo = oscuroActivo() ? "light" : "dark";
      raiz.setAttribute("data-theme", nuevo);
      guardar("chambatex-tema", nuevo);
      pintarBoton();
      return;
    }
    /* diálogos: <button data-abrir="id"> y <button data-cerrar> */
    var a = e.target.closest("[data-abrir]");
    if (a) { var d = document.getElementById(a.getAttribute("data-abrir")); if (d) { d.showModal(); var f = d.querySelector("input:not([disabled]),select,button,[tabindex]:not([tabindex='-1'])"); if (f) f.focus(); } return; }
    var c = e.target.closest("[data-cerrar]");
    if (c) { c.closest("dialog").close(); return; }
    if (e.target.tagName === "DIALOG") { e.target.close(); return; }
    /* copiar número de Yape */
    var cp = e.target.closest("[data-copiar]");
    if (cp && navigator.clipboard) {
      navigator.clipboard.writeText(cp.getAttribute("data-copiar")).then(function () {
        var antes = cp.innerHTML;
        cp.innerHTML = '<i class="ph ph-check" aria-hidden="true"></i>Copiado';
        setTimeout(function () { cp.innerHTML = antes; }, 2000);
      });
      return;
    }
    /* menú de cuenta: se cierra al tocar fuera */
    document.querySelectorAll("details.menu[open]").forEach(function (m) { if (!m.contains(e.target)) m.removeAttribute("open"); });
  });

  /* Esc cierra el menú de cuenta y devuelve el foco */
  document.addEventListener("keydown", function (e) {
    if (e.key !== "Escape") return;
    document.querySelectorAll("details.menu[open]").forEach(function (m) {
      m.removeAttribute("open");
      m.querySelector("summary").focus();
    });
  });

  /* panel de filtros: número de resultados en vivo */
  var panel = document.getElementById("form-filtros");
  if (panel) {
    var boton = panel.querySelector("[data-ver]");
    var temporizador;
    panel.addEventListener("change", function () {
      clearTimeout(temporizador);
      temporizador = setTimeout(function () {
        var datos = new URLSearchParams(new FormData(panel));
        datos.set("conteo", "1");
        fetch(panel.action + "?" + datos.toString(), { headers: { "Accept": "application/json" } })
          .then(function (r) { return r.ok ? r.json() : null; })
          .then(function (j) { if (j && j.n !== null) { var u = (boton.dataset.unidad || "resultado,resultados").split(","); boton.textContent = "Ver " + j.n.toLocaleString("es-PE") + " " + (j.n === 1 ? u[0] : u[1]); } })
          .catch(function () {});
      }, 250);
    });
  }

  /* avisos flotantes: los simples se van a los 6 s (pausan si el mouse o el foco están encima);
     los que tienen "Deshacer" se quedan hasta que la persona los cierre (WCAG 2.2.1) */
  document.querySelectorAll(".toast").forEach(function (t) {
    if (t.querySelector("form")) return;
    var restante = 6000, inicio, id;
    function correr() { inicio = Date.now(); id = setTimeout(quitar, restante); }
    function pausar() { clearTimeout(id); restante -= Date.now() - inicio; }
    function quitar() {
      var tenia = t.contains(document.activeElement);
      t.remove();
      if (tenia) document.getElementById("contenido").focus();
    }
    t.addEventListener("mouseenter", pausar); t.addEventListener("mouseleave", correr);
    t.addEventListener("focusin", pausar); t.addEventListener("focusout", correr);
    correr();
  });
  document.addEventListener("click", function (e) {
    var x = e.target.closest(".toast .cerrar");
    if (!x) return;
    x.closest(".toast").remove();
    document.getElementById("contenido").focus();
  });

  /* reenviar código: cuenta regresiva */
  var reenvio = document.querySelector("[data-espera]");
  if (reenvio) {
    var s = parseInt(reenvio.getAttribute("data-espera"), 10) || 0;
    var btn = reenvio.querySelector("button"), txt = reenvio.querySelector("[data-reenviar]");
    var tic = setInterval(function () {
      s -= 1;
      if (s <= 0) { clearInterval(tic); btn.disabled = false; txt.textContent = "¿No llegó? Reenviar código"; }
      else { txt.textContent = "Puedes pedir otro código en " + s + " s"; }
    }, 1000);
  }

  /* contador de letras (reseñas) */
  document.querySelectorAll("[data-contador-de]").forEach(function (p) {
    var campo = document.getElementById(p.getAttribute("data-contador-de"));
    var min = parseInt(p.getAttribute("data-min"), 10);
    if (!campo) return;
    function pintar() {
      var n = campo.value.trim().length;
      p.textContent = n < min ? n + " de " + min + " letras como mínimo" : n + " letras";
    }
    campo.addEventListener("input", pintar); pintar();
  });

  /* llevar el foco al primer campo con error (solo en formularios, sin pisar un #ancla) */
  var conError = document.querySelector('form [aria-invalid="true"]');
  if (conError && !location.hash) conError.focus();

  /* cabecera fija con desenfoque + sombra al hacer scroll */
  var topEl = document.querySelector(".top");
  if (topEl) {
    var scrTop = function () { topEl.classList.toggle("scrolled", window.scrollY > 4); };
    window.addEventListener("scroll", scrTop, { passive: true });
    scrTop();

  }

  /* revelado progresivo de secciones: el CSS solo las oculta con html.js */
  var revealEls = document.querySelectorAll(".reveal");
  if (revealEls.length && window.IntersectionObserver &&
      !(window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches)) {
    document.documentElement.classList.add("js");
    var ioReveal = new IntersectionObserver(function (entries) {
      entries.forEach(function (e) {
        if (e.isIntersecting) { e.target.classList.add("is-revealed"); ioReveal.unobserve(e.target); }
      });
    }, { threshold: 0.12 });
    revealEls.forEach(function (el) { ioReveal.observe(el); });
  }

  pintarBoton();
})();

/* Interacciones (Percy 19-11-2026: «agrega más interacciones, se ve más profesional»). Council UI + a11y aplicado.
   Todo es mejora: sin JS la web sigue funcionando igual. Respeta «reducir movimiento». */
(function () {
  "use strict";
  var quieto = window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches;

  /* región viva para avisos: existe desde que carga la página (si aparece ya con texto, el lector no la lee) */
  var caja = document.querySelector(".toasts");
  if (!caja) {
    caja = document.createElement("div");
    caja.className = "toasts"; caja.setAttribute("role", "status"); caja.setAttribute("aria-live", "polite");
    document.body.appendChild(caja);
  }
  function avisar(texto, error) {
    var t = document.createElement("div");
    t.className = "toast toast-js";
    t.innerHTML = '<i class="ph ' + (error ? "ph-warning-circle" : "ph-check-circle") + '" aria-hidden="true"></i><span></span>';
    t.querySelector("span").textContent = texto;
    caja.appendChild(t);
    setTimeout(function () { t.classList.add("saliendo"); setTimeout(function () { t.remove(); }, 300); }, error ? 7000 : 3200);
  }

  /* 1. barra de carga arriba al cambiar de página o enviar un formulario (se apaga sola a los 10 s) */
  var barra = document.createElement("div"), tope;
  barra.className = "barra-carga"; barra.setAttribute("aria-hidden", "true");
  document.body.appendChild(barra);
  function terminar() { clearTimeout(tope); barra.classList.remove("activa"); barra.classList.add("lista"); }
  function cargando() {
    barra.classList.remove("lista"); void barra.offsetWidth; barra.classList.add("activa");
    clearTimeout(tope); tope = setTimeout(terminar, 10000);
  }
  document.addEventListener("click", function (e) {
    var a = e.target.closest("a[href]");
    if (!a || e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    if (a.target === "_blank" || a.hasAttribute("download") || a.origin !== location.origin) return;
    if (a.getAttribute("href").charAt(0) === "#" || a.getAttribute("role") === "button") return;
    if (a.pathname === location.pathname && a.search === location.search && a.hash) return;  // ancla en la misma página
    cargando();
  });
  document.addEventListener("submit", function (e) { if (!e.defaultPrevented && e.target.target !== "_blank") cargando(); });
  window.addEventListener("pageshow", terminar);

  /* 2. visor de fotos: anuncios y galería de la ficha, con flechas, teclado y deslizar */
  var grupos = [];
  document.querySelectorAll(".anuncios-ref .carrusel, .gallery, .list .item").forEach(function (g) {
    var fotos = [].slice.call(g.querySelectorAll("a.anuncio-foto img, .thumb img"));
    if (fotos.length) grupos.push(fotos);
  });
  if (grupos.length && window.HTMLDialogElement) {
    var visor = document.createElement("dialog");
    visor.className = "visor"; visor.setAttribute("aria-label", "Foto ampliada");
    visor.innerHTML = '<button class="btn btn-icono visor-cerrar" type="button" aria-label="Cerrar"><i class="ph ph-x" aria-hidden="true"></i></button>' +
      '<button class="btn btn-icono visor-ant" type="button" aria-label="Foto anterior"><i class="ph ph-caret-left" aria-hidden="true"></i></button>' +
      '<figure><img alt=""><figcaption class="small" aria-live="polite"><b class="visor-cuenta"></b><span></span></figcaption></figure>' +
      '<button class="btn btn-icono visor-sig" type="button" aria-label="Foto siguiente"><i class="ph ph-caret-right" aria-hidden="true"></i></button>';
    document.body.appendChild(visor);
    var actual = [], pos = 0, ultimo = null, img = visor.querySelector("img");
    var cuenta = visor.querySelector(".visor-cuenta"), pie = visor.querySelector("figcaption span");
    var mostrar = function (i) {
      pos = (i + actual.length) % actual.length;
      var f = actual[pos];
      img.src = f.currentSrc || f.src; img.alt = f.alt;
      cuenta.textContent = actual.length > 1 ? (pos + 1) + " de " + actual.length : "";
      pie.textContent = f.alt;
      visor.classList.toggle("una", actual.length < 2);
    };
    grupos.forEach(function (fotos) {
      fotos.forEach(function (f, i) {
        var enlace = f.closest("a"), disparador = enlace || f;
        if (enlace) {  // con JS ya no abre otra pestaña: amplía aquí
          enlace.removeAttribute("target");
          var sr = enlace.querySelector(".sr-only"); if (sr) sr.textContent = " (ampliar)";
        } else {
          f.setAttribute("tabindex", "0"); f.setAttribute("role", "button"); f.classList.add("ampliable");
          f.setAttribute("aria-label", f.alt + ", ampliar");
        }
        var abrir = function (e) {
          e.preventDefault(); ultimo = disparador; actual = fotos; mostrar(i);
          visor.showModal(); visor.querySelector(".visor-cerrar").focus();
        };
        disparador.addEventListener("click", abrir);
        if (!enlace) f.addEventListener("keydown", function (e) { if (e.key === "Enter" || e.key === " ") abrir(e); });
      });
    });
    visor.addEventListener("close", function () { if (ultimo) ultimo.focus(); });  // Safari no lo devuelve solo
    visor.addEventListener("click", function (e) {
      if (e.target.closest(".visor-cerrar") || e.target === visor) visor.close();
      else if (e.target.closest(".visor-ant")) mostrar(pos - 1);
      else if (e.target.closest(".visor-sig")) mostrar(pos + 1);
    });
    visor.addEventListener("keydown", function (e) {
      if (e.key === "ArrowLeft") mostrar(pos - 1);
      if (e.key === "ArrowRight") mostrar(pos + 1);
    });
    var x0 = null;
    visor.addEventListener("touchstart", function (e) { x0 = e.touches[0].clientX; }, { passive: true });
    visor.addEventListener("touchend", function (e) {
      if (x0 === null) return;
      var dx = e.changedTouches[0].clientX - x0; x0 = null;
      if (Math.abs(dx) > 50) mostrar(pos + (dx < 0 ? 1 : -1));
    });
  }

  /* 3. compartir: menú del celular (WhatsApp, etc.), o copiar el enlace; si nada funciona, se dice */
  function copiarViejo(texto) {
    var c = document.createElement("textarea");
    c.value = texto; c.setAttribute("readonly", ""); c.style.position = "fixed"; c.style.opacity = "0";
    document.body.appendChild(c); c.select();
    var ok = false; try { ok = document.execCommand("copy"); } catch (err) {}
    c.remove(); return ok;
  }
  document.addEventListener("click", function (e) {
    var b = e.target.closest("[data-compartir]");
    if (!b) return;
    var url = b.getAttribute("data-compartir") || location.href;
    var listo = function () { avisar("Enlace copiado: pégalo en WhatsApp"); };
    var plan_b = function () {
      if (copiarViejo(url)) listo(); else avisar("No se pudo copiar. Copia el enlace de la barra de direcciones.", true);
    };
    if (navigator.share) { navigator.share({ title: document.title, url: url }).catch(function () {}); return; }
    if (navigator.clipboard && window.isSecureContext) navigator.clipboard.writeText(url).then(listo, plan_b);
    else plan_b();
  });

  /* 4. secciones que aparecen al bajar (mismo ritmo que la portada; las tarjetas no, para no pisar su hover) */
  if (!quieto && window.IntersectionObserver) {
    var pendientes = [];
    var ver = function (el) { el.classList.add("visto"); setTimeout(function () { el.style.transitionDelay = ""; }, 700); };
    var io = new IntersectionObserver(function (entradas) {
      entradas.forEach(function (en) { if (en.isIntersecting) { ver(en.target); io.unobserve(en.target); } });
    }, { threshold: 0.08, rootMargin: "0px 0px -40px 0px" });
    var alto = window.innerHeight, n = 0;
    // council UI 22-11-2026: los títulos (.hub-head) no se animan; antes el contenido aparecía sin su título
    document.querySelectorAll("main .sect, main .anuncio-ref").forEach(function (el) {
      if (el.classList.contains("reveal") || el.closest(".reveal, .por-revelar, .carrusel, dialog")) return;
      if (el.getBoundingClientRect().top < alto) return;
      el.classList.add("aparece");
      el.style.transitionDelay = (n++ % 3) * 70 + "ms";
      pendientes.push(el); io.observe(el);
    });
    // red de seguridad: si el observador no avisa (navegador raro), nada se queda invisible
    setTimeout(function () { pendientes.forEach(function (el) { if (!el.classList.contains("visto") && el.getBoundingClientRect().top < window.innerHeight) ver(el); }); }, 4000);
  }
})();
/* Avisos importados largos: 3 líneas y «Ver más» (council UX 22-11-2026: muros de texto en el celular) */
(function () {
  document.querySelectorAll("[data-plegable]").forEach(function (p) {
    if (p.scrollHeight <= p.clientHeight + 2) { p.classList.remove("anuncio-texto-corto"); return; }
    var b = document.createElement("button");
    b.type = "button"; b.className = "btn-link ver-mas"; b.textContent = "Ver más";
    b.setAttribute("aria-expanded", "false"); if (p.id) b.setAttribute("aria-controls", p.id);
    b.addEventListener("click", function () {
      var abierto = p.classList.toggle("anuncio-texto-corto") === false;
      b.textContent = abierto ? "Ver menos" : "Ver más";
      b.setAttribute("aria-expanded", String(abierto));
    });
    p.insertAdjacentElement("afterend", b);
  });
})();

/* Contraseña: botón «Mostrar / Ocultar» (24-11-2026). En el celular es fácil equivocarse al escribirla. */
(function () {
  document.querySelectorAll("input[data-ver-clave]").forEach(function (input) {
    var caja = document.createElement("div");
    caja.className = "clave-caja";
    input.parentNode.insertBefore(caja, input);
    caja.appendChild(input);
    var boton = document.createElement("button");
    boton.type = "button";
    boton.className = "ver-clave";
    boton.textContent = "Mostrar";
    boton.setAttribute("aria-pressed", "false");
    boton.setAttribute("aria-label", "Mostrar contraseña");  // nombre fijo: el estado lo dice aria-pressed
    if (input.id) boton.setAttribute("aria-controls", input.id);
    boton.addEventListener("click", function () {
      var ver = input.type === "password";
      input.type = ver ? "text" : "password";
      boton.textContent = ver ? "Ocultar" : "Mostrar";
      boton.setAttribute("aria-pressed", ver ? "true" : "false");
      input.focus();
    });
    caja.appendChild(boton);
  });
  /* Tras enviar con errores: el foco va al primer campo con error (lee su mensaje por aria-describedby)
     o al aviso general, para que se note en el celular y con lector de pantalla. */
  var conError = document.querySelector('main [aria-invalid="true"]');
  var general = document.querySelector("main .form-error");
  if (conError) conError.focus();
  else if (general) { general.setAttribute("tabindex", "-1"); general.focus(); }
})();

(function () {
  /* Avatar de Mi ficha (Percy 25-11-2026): «Otro personaje» sortea uno nuevo, «Volver al anterior» deshace,
     los detalles quedan plegados y al elegir una foto se ve al toque en el círculo grande. */
  var editor = document.querySelector("[data-avatar-editor]");
  if (!editor || !window.fetch) return;
  var lienzo = document.getElementById("avatar-vista-previa");
  var estado = document.getElementById("avatar-estado") || document.getElementById("avatar-vista-estado");
  var azar = document.querySelector("[data-avatar-azar]") || document.getElementById("avatar-azar");
  var volver = document.querySelector("[data-avatar-volver]") || document.getElementById("avatar-volver");
  var archivo = document.querySelector('.avatar-field input[type="file"]');
  var control = new AbortController();
  var temporizador;
  var ultimoCambio = "";
  var historial = [];
  var pendiente = false;  // hay una vista previa en camino: el dibujo de la pantalla aún no es el de las opciones
  document.querySelectorAll("[data-avatar-azar]").forEach(function (b) { b.hidden = false; });

  function decir(texto) {
    if (!estado) return;
    estado.textContent = "";
    setTimeout(function () { estado.textContent = texto; }, 20);
  }

  function radios() { return editor.querySelectorAll('input[type="radio"]'); }

  function foto() {  // qué opción está marcada en cada grupo, para poder volver atrás
    var f = {};
    radios().forEach(function (i) { if (i.checked) f[i.name] = i.value; });
    return f;
  }

  function marcarActivas() {
    editor.querySelectorAll(".avatar-muestra").forEach(function (l) {
      var i = l.querySelector("input");
      l.classList.toggle("activa", !!(i && i.checked));
    });
  }

  function actualizar() {
    if (!lienzo) { ultimoCambio = ""; pendiente = false; return; }
    var parametros = new URLSearchParams();
    radios().forEach(function (input) {
      if (input.checked && input.name.indexOf("av_") === 0 && input.value) parametros.set(input.name.slice(3), input.value);
    });
    if (editor.dataset.tipo) { parametros.set("tipo", editor.dataset.tipo); parametros.set("ini", editor.dataset.ini || ""); }
    control.abort();
    control = new AbortController();
    lienzo.setAttribute("aria-busy", "true");
    fetch(editor.dataset.url + "?" + parametros.toString(), { signal: control.signal, headers: { "X-Requested-With": "fetch" } })
      .then(function (r) { if (!r.ok) throw new Error("fallo"); return r.text(); })
      .then(function (svg) {
        lienzo.removeAttribute("aria-busy");
        pendiente = false;
        if (!svg) return;
        lienzo.innerHTML = svg;
        if (ultimoCambio) decir(ultimoCambio);
        ultimoCambio = "";
      })
      .catch(function (e) {
        lienzo.removeAttribute("aria-busy");
        if (e.name !== "AbortError") pendiente = false;
        if (e.name !== "AbortError") decir("No se pudo mostrar el personaje. Revisa tu internet e intenta de nuevo.");
      });
  }

  function programar() { pendiente = true; clearTimeout(temporizador); temporizador = setTimeout(actualizar, 80); }

  editor.addEventListener("change", function (e) {
    if (!e.target.name || e.target.name.indexOf("av_") !== 0) return;
    marcarActivas();
    var etiqueta = e.target.closest("label.avatar-muestra");
    var nombre = etiqueta && etiqueta.querySelector(".avatar-muestra-nombre");
    if (nombre && !ultimoCambio) ultimoCambio = nombre.textContent.trim() + " aplicado.";
    programar();
  });

  function aplicar(f) {
    radios().forEach(function (i) { i.checked = f[i.name] === i.value; });
    marcarActivas();
    programar();
  }

  function sortear() {
    historial.push({ opciones: foto(), dibujo: lienzo && !pendiente ? lienzo.innerHTML : "" });
    if (historial.length > 10) historial.shift();
    var nueva = {};
    editor.querySelectorAll(".avatar-opcion").forEach(function (grupo) {
      var opciones = [];
      grupo.querySelectorAll('input[type="radio"]').forEach(function (input) { if (input.value) opciones.push(input); });
      if (opciones.length) { var el = opciones[Math.floor(Math.random() * opciones.length)]; nueva[el.name] = el.value; }
    });
    ultimoCambio = (editor.dataset.tipo ? "Diseño nuevo." : "Personaje nuevo.") + " Se guarda al tocar Guardar.";
    aplicar(nueva);
    document.querySelectorAll("[data-avatar-volver]").forEach(function (b) { b.hidden = false; });
  }

  function deshacer() {
    if (!historial.length) return;
    var anterior = historial.pop();
    radios().forEach(function (i) { i.checked = anterior.opciones[i.name] === i.value; });
    marcarActivas();
    ultimoCambio = "";
    if (lienzo && anterior.dibujo) {  // el mismo dibujo, sin volver a sortear
      clearTimeout(temporizador); control.abort(); pendiente = false;
      lienzo.removeAttribute("aria-busy");
      lienzo.innerHTML = anterior.dibujo;
    } else programar();  // se tocó dos veces muy rápido: se vuelve a dibujar con esas opciones
    decir(editor.dataset.tipo ? "Volviste al diseño anterior." : "Volviste al personaje anterior.");
    document.querySelectorAll("[data-avatar-volver]").forEach(function (b) { b.hidden = !historial.length; });
    if (!historial.length && azar) azar.focus();
  }

  document.querySelectorAll("[data-avatar-azar]").forEach(function (b) { b.addEventListener("click", sortear); });
  document.querySelectorAll("[data-avatar-volver]").forEach(function (b) { b.addEventListener("click", deshacer); });

  // Negocio: el letrero lleva las iniciales del nombre; se actualiza mientras lo escribe
  var campoNombre = document.querySelector('form input[name="nombre"]');
  var PALABRAS_VACIAS = ["de", "del", "la", "las", "el", "los", "en", "y", "con", "para", "e", "a"];
  function iniciales(texto) {
    var palabras = (texto.match(/[A-Za-zÁÉÍÓÚÑáéíóúñ]+/g) || []).filter(function (w) { return PALABRAS_VACIAS.indexOf(w.toLowerCase()) < 0; });
    return (palabras.slice(0, 2).map(function (w) { return w[0]; }).join("") || "C").toUpperCase();
  }
  if (campoNombre && editor.dataset.tipo) campoNombre.addEventListener("input", function () {
    var nuevas = iniciales(campoNombre.value);
    if (nuevas === editor.dataset.ini) return;
    editor.dataset.ini = nuevas;
    clearTimeout(temporizador); pendiente = true;
    temporizador = setTimeout(actualizar, 400);
  });

  // Foto elegida: se ve al toque en el círculo grande (aún no se sube; se guarda con el botón Guardar)
  if (archivo) archivo.addEventListener("change", function () {
    var f = archivo.files && archivo.files[0];
    var circulo = document.querySelector(".avatar-principal .avatar-lienzo");
    if (!f || !circulo || !window.URL) return;
    var vieja = circulo.querySelector("img[data-local]");
    if (vieja) URL.revokeObjectURL(vieja.src);
    circulo.innerHTML = "";
    var img = document.createElement("img");
    img.setAttribute("data-local", "");
    img.alt = "";
    img.src = URL.createObjectURL(f);
    circulo.appendChild(img);
    circulo.closest(".av").classList.remove("av-ilustrado");
    if (azar && circulo.id === "avatar-vista-previa") {
      document.querySelectorAll("[data-avatar-azar], [data-avatar-volver]").forEach(function (b) { b.hidden = true; });
      circulo.removeAttribute("id"); lienzo = null;
    }
    var ayuda = document.getElementById("avatar-hint");
    if (ayuda) ayuda.textContent = "Tu foto se recorta en círculo. Se guarda al tocar Guardar.";
    ultimoCambio = "";
    decir("Foto lista. Se guarda al tocar Guardar.");
  });
})();

(function () {
  var form = document.querySelector("[data-tipo-ficha]");
  if (!form) return;
  form.addEventListener("change", function () {
    if (form.requestSubmit) form.requestSubmit();
    else form.submit();
  });
})();
