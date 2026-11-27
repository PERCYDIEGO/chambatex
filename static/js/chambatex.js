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
    var a = e.target.closest("[data-abrir]:not([data-abrir='tour-chambatex'])");
    if (a) { var d = document.getElementById(a.getAttribute("data-abrir")); if (d) { d.showModal(); var f = d.querySelector("input:not([disabled]),select,button,[tabindex]:not([tabindex='-1'])"); if (f) f.focus(); } return; }
    var c = e.target.closest("[data-cerrar]");
    if (c) { c.closest("dialog").close(); return; }
    if (e.target.tagName === "DIALOG") { e.target.close(); return; }
    /* copiar número de Yape */
    var cp = e.target.closest("[data-copiar]");
    if (cp && navigator.clipboard) {
      navigator.clipboard.writeText(cp.getAttribute("data-copiar")).then(function () {
        var aviso = cp.querySelector(".copiado-aviso");
        if (aviso) aviso.textContent = "Número copiado";
        setTimeout(function () { if (aviso) aviso.textContent = ""; }, 2000);
      });
      return;
    }
    /* menú de cuenta: se cierra al tocar fuera */
    document.querySelectorAll("details.menu[open]").forEach(function (m) { if (!m.contains(e.target)) m.removeAttribute("open"); });
  });

  /* Esc cierra el menú de cuenta y devuelve el foco */
  document.addEventListener("keydown", function (e) {
    if (e.key !== "Escape" || document.querySelector("dialog.tour[open]")) return;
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
    /* 25-11-2026: en el celular el aviso tapaba el botón «Publicar»: si la persona ya empezó a usar un
       formulario de la página (o toca un botón), el aviso ya se leyó y se quita */
    function alUsar(e) {
      if (t.contains(e.target) || !e.target.closest("main form, main button, main a.btn")) return;
      clearTimeout(id); t.remove();
      document.removeEventListener("focusin", alUsar); document.removeEventListener("pointerdown", alUsar);
    }
    document.addEventListener("focusin", alUsar); document.addEventListener("pointerdown", alUsar);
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
    boton.innerHTML = 'Mostrar<span class="sr-only"> contraseña</span>';  // lo que se ve = lo que se dice (WCAG 2.5.3)
    if (input.id) boton.setAttribute("aria-controls", input.id);
    boton.addEventListener("click", function () {
      var ver = input.type === "password";
      input.type = ver ? "text" : "password";
      boton.innerHTML = (ver ? "Ocultar" : "Mostrar") + '<span class="sr-only"> contraseña</span>';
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
  /* Bienvenida (council UX 25-11-2026): la etiqueta del nombre sigue a la opción y la vista baja al campo */
  var caja = document.getElementById("campo-nombre");
  if (!caja) return;
  var etiqueta = caja.querySelector("label");
  var personas = ["personal", "cliente"];
  document.querySelectorAll('.que-haces input[name="rol"]').forEach(function (r) {
    r.addEventListener("change", function () {
      if (etiqueta) etiqueta.firstChild.textContent = personas.indexOf(r.value) >= 0 ? caja.dataset.persona : caja.dataset.negocio;
    });
  });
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
  var formEditor = editor.closest("form");
  var campoNombre = formEditor && formEditor.querySelector('input[name="nombre"]');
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

/* Onboarding 25-11-2026 (Percy: «que entienda y quiera usarlo»). Una ruta por rol y tres pasos con foco.
   Mejora progresiva: si no hay JS, la portada sigue teniendo sus atajos y la sección «Así de fácil». */
(function () {
  "use strict";
  var dialog = document.getElementById("tour-chambatex");
  if (!dialog || !window.HTMLDialogElement) return;
  var quieto = window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches;
  var CLAVE = "chambatex-onboarding-v1";
  var CLAVE_ACTIVO = "chambatex-onboarding-activo";
  var PENDIENTE = "chambatex-onboarding-pendiente";
  var JOURNEY = {cuenta:"cuenta", buscar:"buscar", chamba:"buscar", taller:"buscar", servicio:"buscar",
    publicar:"publicar", ficha:"ficha", verificar:"verificar"};
  var caja = dialog.querySelector(".tour-caja");
  var foco = dialog.querySelector(".tour-foco");
  var panelElegir = dialog.querySelector('[data-tour-panel="elegir"]');
  var panelPasos = dialog.querySelector('[data-tour-panel="pasos"]');
  var num = dialog.querySelector("[data-tour-num]");
  var puntos = dialog.querySelectorAll(".tour-puntos i");
  var para = dialog.querySelector("[data-tour-para]");
  var titulo = dialog.querySelector("[data-tour-titulo]");
  var texto = dialog.querySelector("[data-tour-texto]");
  var boton = dialog.querySelector("[data-tour-siguiente]");
  var botonTexto = dialog.querySelector("[data-tour-boton]");
  var atras = dialog.querySelector("[data-tour-atras]");
  // Council UX 25-11-2026: 2 pasos que bajan a contenido real (una ficha y qué hacer si no hay WhatsApp).
  // Un solo selector por paso: con varios, querySelectorAll los devuelve en orden de página y marcaba otra tarjeta.
  var FICHA = "#car-recientes .card";
  var FICHA_TALLER = '#car-recientes .card[data-tipo="taller"]';
  var FICHA_SERVICIO = '#car-recientes .card[data-tipo="proveedor"]';
  var PASOS = {
    cuenta: [
      { para: "Crear mi cuenta", titulo: "Entra y crea tu cuenta", texto: "Arriba está «Entrar». Al cerrar esta guía, tócalo y elige «Crear mi cuenta gratis». Solo te pedimos tu celular y una clave.", sel: '[data-tour="entrar"]' },
      { para: "Crear mi cuenta", titulo: "Elige qué haces", texto: "Después te preguntamos: maquinista, taller, taller que busca personal, servicio, tienda, marca o buscar taller. Eso decide qué ves y qué avisos puedes publicar.", sel: null },
      { para: "Crear mi cuenta", titulo: "Después ves tu ficha y tus avisos", texto: "Talleres, servicios y tiendas completan su ficha. Maquinistas ven trabajos; clientes y marcas publican pedidos sin ficha.", sel: '[data-tour="publicar"]', alt: '[data-tour="entrar"]', cta: "Crear cuenta gratis", ir: "/cuenta/crear-cuenta/?next=/cuenta/bienvenida/" }
    ],
    buscar: [
      { para: "Buscar información", titulo: "Escribe lo que necesitas", texto: "Polos, bordado, Gamarra… Escribe una palabra y toca Buscar. Verás fichas reales con foto, zona y WhatsApp.", sel: '[data-tour="buscar"]' },
      { para: "Buscar información", titulo: "O entra por un atajo", texto: "Toca «Busco taller», «Busco trabajo» o «Busco servicio». Cada ficha dice qué hace, dónde está y cómo contactar.", sel: '[data-tour="taller"]', alt: '[data-tour="chamba"]', cta: "Ver talleres", ir: "/talleres/" }
    ],
    chamba: [
      { para: "Busco trabajo", titulo: "Estos talleres buscan personal", texto: "Cada aviso del mural dice el oficio, la zona y cuándo lo publicó. Tócalo para ver el anuncio completo.", sel: ".pizarra-lista .cartel", alt: '[data-tour="chamba"]' },
      { para: "Busco trabajo", titulo: "Escríbeles o deja que te encuentren", texto: "Si dejó WhatsApp, le hablas al toque. Si no, crea tu perfil gratis con tu oficio y los talleres te escriben.", sel: '[data-tour="chamba"]', cta: "Ver quién contrata", ir: "/talleres/?personal=1" }
    ],
    taller: [
      { para: "Busco taller", titulo: "Así se ve una ficha de taller", texto: "Ves qué hace, en qué zona está, sus fotos y lo que dice la gente. Entra para ver más y escribirle.", sel: FICHA_TALLER, alt: '[data-tour="taller"]' },
      { para: "Busco taller", titulo: "¿No tiene WhatsApp o no lo encuentras?", texto: "Publica gratis lo que necesitas (prenda, cantidad y fecha) y los talleres te escriben por ChambaTex.", sel: '[data-tour="publicar"]', cta: "Publicar mi pedido", ir: "/avisos/nuevo/" }
    ],
    servicio: [
      { para: "Busco servicio", titulo: "Así se ve una ficha de servicio", texto: "Bordado, estampado, corte, ojal y botón… Cada ficha dice qué hace, la zona y sus fotos.", sel: '[data-tour="servicio"]', alt: FICHA_SERVICIO },
      { para: "Busco servicio", titulo: "¿No tiene WhatsApp?", texto: "Publica tu pedido gratis y los servicios te escriben. Cotizas y cierras el trato con una propuesta.", sel: '[data-tour="publicar"]', cta: "Publicar mi pedido", ir: "/avisos/nuevo/" }
    ],
    publicar: [
      { para: "Publicar aviso", titulo: "Tu aviso, gratis y en un minuto", texto: "Pide personal, clientes o un servicio. Tienes 1 aviso gratis activo a la vez.", sel: '[data-tour="publicar"]' },
      { para: "Publicar aviso", titulo: "Te escriben por ChambaTex", texto: "Así se ve quien te responde: su ficha dice el oficio, la zona y las fotos. Contestas por Mensajes, sin dar tu número.", sel: FICHA, cta: "Crear mi aviso", ir: "/avisos/nuevo/" }
    ],
    ficha: [
      { para: "Mi ficha", titulo: "Primero dices qué eres", texto: "Elige taller, servicio, tienda o maquinista. Con eso se arma tu ficha y cambia el dibujo.", sel: '[data-tour="ficha-tipo"]' },
      { para: "Mi ficha", titulo: "Pon tu zona y una foto", texto: "La zona y la foto son lo que la gente ve primero en las búsquedas. Sin foto sale tu personaje.", sel: '[data-tour="ficha-foto"]' },
      { para: "Mi ficha", titulo: "Guarda y mira cómo te ven", texto: "«Guardar» publica tu ficha. Después puedes verla y, si quieres, destacarla con un plan.", sel: '[data-tour="ficha-guardar"]', cta: "Entendido" }
    ],
    verificar: [
      { para: "Confirmar celular", titulo: "Confirma por WhatsApp", texto: "Escríbenos desde este número y el equipo lo marca como confirmado. Publicar y chatear pide este paso.", sel: ".verificar-card .btn-wa" }
    ]
  };
  var ruta = null, paso = 0, ultimo = null, activo = true, journey = "", cerro = false;

  function leido() { try { return localStorage.getItem(CLAVE) === "1"; } catch (e) { return false; } }
  function marcado(j) { try { return localStorage.getItem("chambatex-onboarding-" + j + "-v1") === "1"; } catch (e) { return false; } }
  function marcar() {
    try {
      if (!journey) localStorage.setItem(CLAVE, "1");
      else localStorage.setItem("chambatex-onboarding-" + journey + "-v1", "1");
    } catch (e) {}
  }
  function avisar(accion) {
    try {
      var detail = { journey: journey || (ruta && JOURNEY[ruta]) || "", ruta: ruta || "", paso: paso + 1, accion: accion, ts: Date.now() };
      window.dispatchEvent(new CustomEvent("chambatex-onboarding", { detail: detail }));
      var registro = [];
      try { registro = JSON.parse(localStorage.getItem("chambatex-onboarding-eventos") || "[]"); } catch (err) { registro = []; }
      if (!Array.isArray(registro)) registro = [];
      registro.push(detail);
      if (registro.length > 50) registro = registro.slice(-50);
      localStorage.setItem("chambatex-onboarding-eventos", JSON.stringify(registro));
    } catch (e) {}
  }
  function pintarToggle() {
    var b = document.getElementById("onboarding-toggle");
    if (b) {
      b.setAttribute("aria-pressed", activo ? "true" : "false");
      b.setAttribute("aria-label", activo ? "Guías: sí. Toca para desactivar" : "Guías: no. Toca para activar");
      b.setAttribute("data-estado", activo ? "sí" : "no");
      b.classList.toggle("apagado", !activo);
      var t = b.querySelector("[data-onboarding-toggle-txt]");
      if (t) t.textContent = activo ? "Guías: sí" : "Guías: no";
    }
    document.documentElement.setAttribute("data-onboarding", activo ? "1" : "0");
    document.body.setAttribute("data-onboarding", activo ? "1" : "0");
  }
  function elegir() {
    journey = ""; ruta = null; paso = 0;
    dialog.removeAttribute("data-paso");
    panelElegir.hidden = false; panelPasos.hidden = true;
    foco.style.opacity = "";
    if (window.innerWidth < 600) {
      caja.classList.add("tour-caja-movil"); caja.style.left = ""; caja.style.top = "";
    } else {
      caja.classList.remove("tour-caja-movil"); caja.style.left = ""; caja.style.top = "";
    }
  }
  function enfocar() {
    try { titulo.focus({ preventScroll: true }); } catch (e) { titulo.focus(); }
  }
  function traer(objetivo, conFoco) {
    var carrusel = objetivo.closest ? objetivo.closest("#car-recientes") : null;
    if (carrusel) {
      var cr = carrusel.getBoundingClientRect(), rr = objetivo.getBoundingClientRect();
      carrusel.scrollLeft += rr.left - cr.left - 8;
    }
    var movil = window.innerWidth < 600;
    var r = objetivo.getBoundingClientRect();
    var fijo = objetivo.closest && objetivo.closest("header.top");
    if (!fijo) {
      var y = r.top + window.pageYOffset - (movil ? 76 : (window.innerHeight - r.height) / 2);
      window.scrollTo({ top: Math.max(0, y), behavior: "auto" });
    }
    requestAnimationFrame(function () {
      requestAnimationFrame(function () { colocar(objetivo); if (conFoco) enfocar(); });
    });
  }
  function visible(sel) {
    if (!sel) return null;
    var lista = document.querySelectorAll(sel);
    for (var i = 0; i < lista.length; i++) {
      var r = lista[i].getBoundingClientRect();
      if (r.width && r.height) return lista[i];
    }
    return null;
  }
  function colocar(el) {
    var r = el.getBoundingClientRect();
    if (!r.width && !r.height) return;
    var enCabecera = !!(el.closest && el.closest("header.top")) || r.top < 70;
    var arriba = enCabecera ? 4 : 76, abajo = 76;
    var w = Math.min(r.width + 16, window.innerWidth - 16);
    var h = Math.min(r.height + 16, Math.max(80, window.innerHeight - arriba - abajo - 12));
    var x = r.left + r.width / 2, y = r.top + r.height / 2;
    x = Math.max(w / 2 + 8, Math.min(window.innerWidth - w / 2 - 8, x));
    y = Math.max(arriba + h / 2, Math.min(window.innerHeight - abajo - h / 2, y));
    foco.style.left = x + "px";
    foco.style.top = y + "px";
    foco.style.width = w + "px";
    foco.style.height = h + "px";
    var movil = window.innerWidth < 600;
    caja.classList.toggle("tour-caja-movil", movil);
    if (movil) { caja.style.left = ""; caja.style.top = ""; return; }
    var ancho = caja.offsetWidth || 360, alto = caja.offsetHeight || 220, x, y;
    var derecha = window.innerWidth - r.right, izquierda = r.left;
    if (!enCabecera && (derecha >= ancho + 48 || izquierda >= ancho + 48)) {  // al costado libre, para no tapar lo que se señala
      x = derecha >= izquierda ? r.right + 24 + ancho / 2 : r.left - 24 - ancho / 2;
      y = r.top + r.height / 2;
    } else {
      x = Math.max(ancho / 2 + 12, Math.min(window.innerWidth - ancho / 2 - 12, r.left + r.width / 2));
      y = r.bottom + alto / 2 + 24;
      if (y + alto / 2 > window.innerHeight - 12) y = r.top - alto / 2 - 24;
    }
    y = Math.max(alto / 2 + 12, Math.min(window.innerHeight - alto / 2 - 12, y));
    caja.style.left = x + "px"; caja.style.top = y + "px";
  }
  function mostrar(i) {
    var lista = PASOS[ruta];
    if (!lista) return;
    paso = Math.max(0, Math.min(lista.length - 1, i));
    var p = lista[paso];
    panelElegir.hidden = true; panelPasos.hidden = false;
    dialog.setAttribute("data-paso", String(paso + 1));
    journey = JOURNEY[ruta] || ruta || "";
    dialog.setAttribute("data-onboarding-journey", journey);
    document.body.setAttribute("data-onboarding-journey", journey);
    num.textContent = "Paso " + (paso + 1) + " de " + lista.length;
    avisar("paso");
    var barra = dialog.querySelector(".tour-linea i");
    if (barra) barra.style.width = Math.round((paso + 1) / lista.length * 100) + "%";
    for (var k = 0; k < puntos.length; k++) { puntos[k].classList.toggle("actual", k === paso); puntos[k].hidden = k >= lista.length; }
    para.textContent = p.para; titulo.textContent = p.titulo; texto.textContent = p.texto;
    botonTexto.textContent = paso === lista.length - 1 ? (p.cta || "Empezar") : "Siguiente";
    atras.hidden = paso === 0;
    var objetivo = visible(p.sel) || (p.alt && visible(p.alt));
    if (objetivo) {
      foco.style.opacity = "";
      traer(objetivo, true);
    } else {
      foco.style.opacity = "0";
      if (window.innerWidth < 600) {
        caja.classList.add("tour-caja-movil"); caja.style.left = ""; caja.style.top = "";
      } else {
        caja.classList.remove("tour-caja-movil"); caja.style.left = ""; caja.style.top = "";
      }
      enfocar();
    }
  }
  function iniciar(r) {
    if (!PASOS[r] || !activo) return;
    if (r === "cuenta" && document.body.getAttribute("data-autenticado") === "1") r = "buscar";
    ruta = r;
    journey = JOURNEY[r] || r;
    cerro = false;
    dialog.setAttribute("data-onboarding-journey", journey);
    document.body.setAttribute("data-onboarding-journey", journey);
    if (!dialog.open) dialog.showModal();
    mostrar(0);
    avisar("inicio");
  }
  function abrir() {
    if (!dialog.open) dialog.showModal();
    elegir();
    var nota = dialog.querySelector("[data-tour-nota]");
    if (nota) {
      var visibles = 0, caps = dialog.querySelectorAll(".tour-capitulo");
      for (var i = 0; i < caps.length; i++) if (caps[i].offsetParent) visibles++;
      nota.textContent = visibles + " guías y 4 atajos";
    }
    var t = dialog.querySelector('.tour-elegir .tour-titulo');
    if (t) { try { t.focus({ preventScroll: true }); } catch (e) { t.focus(); } }
  }

  document.addEventListener("click", function (e) {
    var tg = e.target.closest("[data-onboarding-toggle]");
    if (tg) {
      activo = !activo;
      try { localStorage.setItem(CLAVE_ACTIVO, activo ? "1" : "0"); } catch (err) {}
      pintarToggle();
      avisar(activo ? "activar" : "desactivar");
      if (!activo && dialog.open) { cerro = true; dialog.close(); }
      return;
    }
    var rp = e.target.closest("[data-onboarding-replay]");
    if (rp) {
      var cual = rp.getAttribute("data-onboarding-replay") || "elegir";
      if (cual === "ficha" && document.body.getAttribute("data-tiene-ficha") !== "1") cual = "publicar";
      if (!activo) { activo = true; try { localStorage.setItem(CLAVE_ACTIVO, "1"); } catch (err) {} pintarToggle(); }
      var menu = rp.closest("details.menu");
      if (menu) menu.removeAttribute("open");
      ultimo = menu ? (menu.querySelector("summary") || document.getElementById("contenido")) : rp;
      if (cual === "ficha" && !document.querySelector('[data-tour="ficha-tipo"]')) {
        try { localStorage.removeItem("chambatex-onboarding-ficha-v1"); localStorage.setItem(PENDIENTE, "ficha"); } catch (err) {}
        window.location.href = "/mi-ficha/";
        return;
      }
      if (cual === "elegir") abrir(); else iniciar(cual);
      return;
    }
    var b = e.target.closest("[data-ruta]");
    if (b && PASOS[b.getAttribute("data-ruta")] && (dialog.contains(b) || b.closest("[data-onboarding]"))) {
      if (!ultimo) ultimo = b;
      iniciar(b.getAttribute("data-ruta"));
      return;
    }
    var a = e.target.closest('[data-abrir="tour-chambatex"]:not([data-ruta])');
    if (a && !dialog.contains(a)) { if (!ultimo) ultimo = a; abrir(); }
  });
  dialog.addEventListener("click", function (e) {
    if (e.target.closest("[data-tour-saltar]")) { avisar("saltar"); marcar(); cerro = true; dialog.close(); }
    else if (e.target.closest("[data-tour-elegir]")) abrir();
    else if (e.target.closest("[data-tour-atras]")) mostrar(paso - 1);
    else if (e.target.closest("[data-tour-siguiente]")) {
      var p = PASOS[ruta] && PASOS[ruta][paso];
      if (paso === PASOS[ruta].length - 1) {
        avisar("final"); marcar(); cerro = true;
        if (p && p.ir) window.location.href = p.ir; else dialog.close();
      } else mostrar(paso + 1);
    }
  });
  dialog.addEventListener("close", function () {
    if (!cerro) { avisar("cerrar"); marcar(); } else cerro = false;
    var volver = ultimo && ultimo !== document.body && document.contains(ultimo) ? ultimo : document.getElementById("contenido");
    if (volver) volver.focus();
    ultimo = null;
    document.body.setAttribute("data-onboarding-journey", "");
  });
  var tamanioPendiente = 0;
  function recolocar() {
    if (!dialog.open || !ruta || panelPasos.hidden !== false) return;
    cancelAnimationFrame(tamanioPendiente);
    tamanioPendiente = requestAnimationFrame(function () {
      var pp = PASOS[ruta][paso], objetivo = visible(pp.sel) || (pp.alt && visible(pp.alt));
      if (objetivo) traer(objetivo, false);
    });
  }
  window.addEventListener("resize", recolocar);
  if (window.visualViewport) window.visualViewport.addEventListener("resize", recolocar);

  // Auto-abierto solo la primera visita: no se repite al volver. Se marca como
  // leído cuando el usuario lo cierra por decisión propia (Saltar / finalizar).
  try { activo = localStorage.getItem(CLAVE_ACTIVO) !== "0"; } catch (e) { activo = true; }
  pintarToggle();
  var pedido = (window.location.search.match(/[?&]tour=(cuenta|buscar|chamba|taller|servicio|publicar|ficha|verificar)(?:&|$)/) || [])[1];
  if (pedido === "cuenta" && document.body.getAttribute("data-autenticado") === "1") pedido = "buscar";
  if (pedido) {
    ultimo = document.querySelector('[data-abrir="tour-chambatex"]') || document.getElementById("contenido");
    iniciar(pedido);
  } else if (activo && document.querySelector('[data-tour="ficha-tipo"]')) {
    var pendiente = null;
    try { pendiente = localStorage.getItem(PENDIENTE); localStorage.removeItem(PENDIENTE); } catch (e) {}
    if (pendiente === "ficha" && !marcado("ficha")) { ultimo = document.getElementById("contenido"); iniciar("ficha"); }
  } else if (activo && !leido() && window.location.pathname === "/") {
    ultimo = document.activeElement;
    abrir();
  }
})();

/* Pizarra de avisos clasificados de la portada: cambia un aviso cada 10 s, de a uno y con fundido.
   Council 25-11-2026: quieta si la persona prefiere menos movimiento, con el mouse, el foco o el dedo encima
   (banderas separadas: sacar el mouse no la reanuda si el foco sigue dentro), al hacer scroll, si no está a la
   vista, con la pestaña oculta, con la guía abierta o con «Pausar avisos». Nunca reemplaza el aviso que tiene el foco. */
(function () {
  "use strict";
  var pz = document.querySelector("[data-pizarra]");
  if (!pz) return;
  var lista = pz.querySelector(".pizarra-lista"), reserva = pz.querySelector("[data-pizarra-reserva]");
  var boton = pz.querySelector("[data-pizarra-pausa]");
  if (!lista || !boton) return;
  if (window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  var pausado = false, raton = false, foco = false, dedoHasta = 0, scrollHasta = 0, aLaVista = true, turno = 0, vueltas = 0;
  boton.hidden = false;
  var icono = boton.querySelector("i");
  boton.addEventListener("click", function () {
    pausado = !pausado;
    // Sin aria-pressed: el nombre cambia (Pausar ↔ Seguir) y no se contradice con un estado «presionado».
    boton.querySelector("[data-pausa-txt]").textContent = pausado ? "Seguir" : "Pausar";
    if (icono) icono.className = "ph " + (pausado ? "ph-play" : "ph-pause");
  });
  pz.addEventListener("mouseenter", function () { raton = true; });
  pz.addEventListener("mouseleave", function () { raton = false; });
  pz.addEventListener("focusin", function () { foco = true; });
  pz.addEventListener("focusout", function (e) { foco = !!(e.relatedTarget && pz.contains(e.relatedTarget)); });
  pz.addEventListener("touchstart", function () { dedoHasta = Date.now() + 10000; }, { passive: true });
  window.addEventListener("scroll", function () { scrollHasta = Date.now() + 1500; }, { passive: true });
  if ("IntersectionObserver" in window) {
    new IntersectionObserver(function (es) { aLaVista = es[0].isIntersecting; }, { threshold: 0.6 }).observe(lista);
  }
  setInterval(function () {
    var ahora = Date.now();
    if (pausado || raton || foco || ahora < dedoHasta || ahora < scrollHasta || !aLaVista || document.hidden ||
        !lista.offsetParent || document.querySelector("dialog.tour[open]")) return;
    var visibles = lista.children;
    if (visibles.length < 2) return;
    if (++vueltas > 12) return; // a los 2 minutos se queda quieto (lector de pantalla en modo lectura no da focusin)
    var viejo = visibles[turno % visibles.length];
    turno++;
    if (viejo.contains(document.activeElement)) return;
    var hayReserva = reserva && reserva.content.children.length;
    if (!hayReserva) {
      // Sin reserva: el aviso pasa al final, para que la página nunca quede quieta.
      viejo.classList.add("cartel-sale");
      setTimeout(function () { lista.appendChild(viejo); viejo.classList.remove("cartel-sale"); }, 300);
      return;
    }
    viejo.classList.add("cartel-sale");
    setTimeout(function () {
      var nuevo = reserva.content.firstElementChild;
      if (!nuevo) { viejo.classList.remove("cartel-sale"); return; }
      var fuera = viejo.cloneNode(true); fuera.classList.remove("cartel-sale");
      reserva.content.appendChild(fuera);
      nuevo.classList.add("cartel-entra");
      lista.replaceChild(nuevo, viejo);
      setTimeout(function () { nuevo.classList.remove("cartel-entra"); }, 320);
    }, 300);
  }, 10000);
})();

/* Bienvenida: el primer paso ya está marcado; al elegir rol avanza la cartilla y dice qué pasa después. */
(function () {
  "use strict";
  var pasos = document.querySelector("[data-bi-pasos]");
  if (!pasos) return;
  var items = pasos.querySelectorAll("[data-bi-paso]");
  var vista = document.querySelector("[data-bi-vista]");
  var mensaje = document.querySelector("[data-bi-mensaje]");
  var replayFicha = document.querySelector('[data-onboarding-replay="ficha"]');
  var CON_FICHA = ["personal", "taller", "taller_personal", "servicio", "tienda"];
  function tieneFicha(v) { return CON_FICHA.indexOf(v) !== -1; }
  function pintarReplay() {
    var elegido = document.querySelector('.que-haces input[name="rol"]:checked');
    if (replayFicha) replayFicha.hidden = !tieneFicha(elegido && elegido.value);
  }
  function marcar(n) {
    items.forEach(function (li) {
      var k = parseInt(li.getAttribute("data-bi-paso"), 10);
      li.classList.toggle("actual", k === n);
      li.classList.toggle("hecho", k < n);
      if (k === n) li.setAttribute("aria-current", "step"); else li.removeAttribute("aria-current");
    });
  }
  var campo = document.getElementById("campo-nombre");
  var nombre = campo && campo.querySelector("input");
  document.querySelectorAll('.que-haces input[name="rol"]').forEach(function (r) {
    r.addEventListener("change", function () {
      if (!r.checked) return;
      pintarReplay();
      if (campo && window.innerWidth < 640) {
        var quieto = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
        setTimeout(function () { campo.scrollIntoView({ behavior: quieto ? "auto" : "smooth", block: "center" }); }, 250);
      }
      if (mensaje) {
        var etiqueta = r.closest(".que-haces-op");
        var texto = etiqueta && etiqueta.getAttribute("data-bi-preview");
        if (texto) { mensaje.textContent = texto; if (vista) { vista.classList.remove("actualiza"); void vista.offsetWidth; vista.classList.add("actualiza"); } }
      }
    });
  });
  if (nombre) {
    if (nombre.value.trim()) marcar(2);
    nombre.addEventListener("input", function () { marcar(nombre.value.trim() ? 2 : 1); });
  }
  pintarReplay();
  var form = pasos.parentElement && pasos.parentElement.querySelector("form");
  if (form) form.addEventListener("submit", function () {
    marcar(3);
    var elegido = document.querySelector('.que-haces input[name="rol"]:checked');
    var valor = elegido && elegido.value;
    if (tieneFicha(valor)) {
      try { localStorage.setItem("chambatex-onboarding-pendiente", "ficha"); } catch (e) {}
    }
  });
})();
