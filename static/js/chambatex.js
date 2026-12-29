/* ChambaTex · comportamiento mínimo. La web funciona sin JS; esto solo mejora. */
(function () {
  "use strict";
  var raiz = document.documentElement;
  var guardar = function (k, v) { try { localStorage.setItem(k, v); } catch (e) {} };

  /* 28-12-2026: foto que no carga (Supabase sin cupo, borrada) → dibujo neutro en vez del ícono roto del navegador */
  var SIN_FOTO = "data:image/svg+xml," + encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" width="320" height="240" viewBox="0 0 320 240" fill="none" stroke="#7D838E" stroke-width="6" stroke-linecap="round" stroke-linejoin="round"><rect x="115" y="80" width="90" height="80" rx="10"/><circle cx="142" cy="106" r="8"/><path d="M118 148l28-24 18 15 16-13 22 20"/></svg>');
  function fotoCaida(img) {
    if (img.tagName !== "IMG" || img.src === SIN_FOTO || img.closest(".chat-adj-foto")) return;  /* chat: se deja el enlace para reintentar */
    img.dataset.caida = "1";
    ["role", "tabindex", "aria-label"].forEach(function (k) { img.removeAttribute(k); });
    img.classList.remove("ampliable");
    var a = img.closest("a");
    if (a && a.href === img.src) {  /* abriría el mensaje de error de Supabase */
      a.removeAttribute("href");
      a.querySelectorAll(".sr-only").forEach(function (t) { t.remove(); });
    }
    var av = img.closest(".av"), dibujo = img.nextElementSibling;
    if (av && dibujo && dibujo.matches("template")) {  /* logo: su personaje, como quien no subió logo (va dentro de .thumb: antes que la portada) */
      av.classList.add("av-ilustrado"); img.replaceWith(dibujo.content.cloneNode(true)); return;
    }
    var caja = img.closest(".thumb"), prenda = img.nextElementSibling;
    var rotulo = caja && caja.querySelector(".thumb-fuente");
    if (rotulo) rotulo.remove();  /* «Foto de su anuncio» sobre un dibujo confunde */
    if (prenda && prenda.matches(".sin-foto[hidden]")) { prenda.hidden = false; img.remove(); return; }  /* pedido: ícono de su prenda */
    if (caja && caja.classList.contains("den-foto")) { caja.classList.remove("den-foto", "thumb-anuncio"); img.remove(); return; }  /* portada: queda la tela denim */
    if (img.alt) img.alt = "Foto no disponible por ahora";
    img.style.objectFit = "contain";
    img.style.objectPosition = "center";
    img.removeAttribute("srcset");
    img.src = SIN_FOTO;
  }
  document.addEventListener("error", function (e) { fotoCaida(e.target); }, true);
  document.querySelectorAll("img").forEach(function (img) {  /* las que fallaron antes de cargar este script: se piden de nuevo */
    if (img.currentSrc && img.complete && !img.naturalWidth) img.src = img.src;
  });

  /* tema: claro → oscuro → rosado → claro (Claude 09-12-2026: rosado = claro + data-tono="rosa") */
  function oscuroActivo() {
    var t = raiz.getAttribute("data-theme");
    return t === "dark" || (!t && matchMedia("(prefers-color-scheme: dark)").matches);
  }
  function temaActual() { return raiz.getAttribute("data-tono") === "rosa" ? "rosado" : (oscuroActivo() ? "dark" : "light"); }
  var SIGUIENTE = { light: "dark", dark: "rosado", rosado: "light" };
  function colorBarra(t) {  /* barra del navegador del celular acompaña al rosado */
    document.querySelectorAll('meta[name="theme-color"]').forEach(function (m) {
      if (!m.dataset.orig) m.dataset.orig = m.getAttribute("content");
      m.setAttribute("content", t === "rosado" ? "#FAF3F6" : m.dataset.orig);
    });
  }
  var BOTON = { light: ["ph-moon", "Usar tema oscuro"], dark: ["ph-flower", "Usar tema rosado"], rosado: ["ph-sun", "Usar tema claro"] };
  function pintarBoton() {
    var b = document.getElementById("tema");
    if (!b) return;
    var v = BOTON[temaActual()];
    b.innerHTML = '<i class="ph ' + v[0] + '" aria-hidden="true"></i>';
    b.setAttribute("aria-label", v[1]);
    b.setAttribute("title", v[1]);
  }

  document.addEventListener("click", function (e) {
    if (e.target.closest("#tema")) {
      var nuevo = SIGUIENTE[temaActual()];
      raiz.setAttribute("data-theme", nuevo === "rosado" ? "light" : nuevo);
      if (nuevo === "rosado") raiz.setAttribute("data-tono", "rosa"); else raiz.removeAttribute("data-tono");
      guardar("chambatex-tema", nuevo);
      pintarBoton();
      colorBarra(nuevo);
      var vivo = document.getElementById("tema-vivo");
      if (vivo) vivo.textContent = "Tema " + { light: "claro", dark: "oscuro", rosado: "rosado" }[nuevo] + " activado";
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
        if (aviso) aviso.textContent = cp.getAttribute("data-copiado") || "Número copiado";
        setTimeout(function () { if (aviso) aviso.textContent = ""; }, 2000);
      });
      return;
    }
    /* menú de cuenta: se cierra al tocar fuera */
    document.querySelectorAll("details.menu[open]").forEach(function (m) { if (!m.contains(e.target)) m.removeAttribute("open"); });
  });

  /* Percy 07-12-2026 («2 botones de mi cuenta arriba y abajo»; «el símbolo de perfil se corta»): en el celular el
     menú de cuenta se abre desde «Mi cuenta» de la barra de abajo; arriba ya no sale. */
  document.querySelectorAll("[data-abrir-menu]").forEach(function (b) {
    b.addEventListener("click", function (e) {
      var m = document.querySelector("details.menu");
      if (!m || window.innerWidth >= 900) return;  // sin menú o en escritorio: el enlace funciona normal
      e.preventDefault();
      e.stopPropagation();
      var abrir = !m.open;
      m.open = abrir;
      b.setAttribute("aria-expanded", abrir ? "true" : "false");
      if (abrir) { var p = m.querySelector(".menu-list a, .menu-list button"); if (p) p.focus(); }
    });
  });
  document.querySelectorAll("details.menu").forEach(function (m) {
    m.addEventListener("focusout", function (e) {
      if (window.innerWidth >= 900 || !m.open) return;
      var a = e.relatedTarget;
      if (a && !m.contains(a) && !a.matches("[data-abrir-menu]")) m.removeAttribute("open");
    });
  });
  document.addEventListener("toggle", function (e) {
    if (e.target.matches && e.target.matches("details.menu") && !e.target.open) {
      var b = document.querySelector("[data-abrir-menu]");
      if (b) b.setAttribute("aria-expanded", "false");
    }
  }, true);

  /* Esc cierra el menú de cuenta y devuelve el foco */
  document.addEventListener("keydown", function (e) {
    if (e.key !== "Escape" || document.querySelector("dialog.tour[open]")) return;
    document.querySelectorAll("details.menu[open]").forEach(function (m) {
      m.removeAttribute("open");
      var abajo = document.querySelector("[data-abrir-menu]");
      var s = m.querySelector("summary");
      if (abajo) abajo.setAttribute("aria-expanded", "false");
      (s && s.getBoundingClientRect().width ? s : abajo || s).focus();
    });
  });

  /* panel de filtros: número de resultados en vivo */
  var panel = document.getElementById("form-filtros");
  if (panel) {
    if (!panel.querySelector("[data-ver]")) return; // guard: no botón de ver → no hay conteo en vivo
    var temporizador;
    panel.addEventListener("change", function (ev) {
      clearTimeout(temporizador);
      // Claude 07-12-2026 (council): en el celular, al elegir «Insumos»/«Máquinas» cambian los grupos: se rearma la hoja
      if (ev.target && ev.target.name === "categoria" && !matchMedia("(min-width:1100px)").matches) {
        var d2 = new URLSearchParams(new FormData(panel));
        fetch(panel.action + "?" + d2.toString(), { headers: { "X-Requested-With": "fetch" }, credentials: "same-origin" })
          .then(function (r) { return r.ok ? r.text() : null; })
          .then(function (html) {
            if (!html) return;
            var f = new DOMParser().parseFromString(html, "text/html").querySelector("#form-filtros");
            if (f) { panel.innerHTML = f.innerHTML; var v = panel.querySelector('input[name="categoria"]:checked'); if (v) v.focus(); }
          }).catch(function () {});
      }
      temporizador = setTimeout(function () {
        var boton = panel.querySelector("[data-ver]");
        if (!boton) return;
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
  document.querySelectorAll("[data-saludo-cerrar]").forEach(function (b) { b.hidden = false; }); // sin JS no se ofrece cerrar
  /* saludo al entrar (includes/saludo.html): se queda hasta que lo cierran o cambian de página */
  document.addEventListener("click", function (e) {
    var s = e.target.closest("[data-saludo-cerrar]");
    if (!s) return;
    s.closest("[data-saludo]").remove();
    document.getElementById("contenido").focus();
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
    t.className = "toast toast-js " + (error ? "toast-error" : "toast-success");
    t.innerHTML = '<span class="toast-icono" aria-hidden="true"><i class="ph-fill ' + (error ? "ph-warning-circle" : "ph-check-circle") + '"></i></span><span class="toast-msg"></span>';
    t.querySelector(".toast-msg").textContent = texto;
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
      fotos.forEach(function (f) {
        if (f.dataset.caida) return;
        var enlace = f.closest("a"), disparador = enlace || f;
        if (enlace) {  // con JS ya no abre otra pestaña: amplía aquí
          enlace.removeAttribute("target");
          var sr = enlace.querySelector(".sr-only"); if (sr) sr.textContent = " (ampliar)";
        } else {
          f.setAttribute("tabindex", "0"); f.setAttribute("role", "button"); f.classList.add("ampliable");
          f.setAttribute("aria-label", f.alt + ", ampliar");
        }
        var abrir = function (e) {
          e.preventDefault();
          if (f.dataset.caida) return;
          ultimo = disparador; actual = fotos.filter(function (x) { return !x.dataset.caida; }); mostrar(actual.indexOf(f));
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
  /* Percy 01/02-12-2026: Messenger y «Comentar» copian el mensaje. Council 02-12: se avisa si se copió o no, y en la
     misma pestaña se espera a la copia antes de salir (antes se cortaba en iOS y fallaba sin decir nada) */
  document.addEventListener("submit", function (e) {
    var f = e.target.closest && e.target.closest("form[data-copiar-fb]");
    if (!f || f.dataset.copiado) return;
    var t = f.getAttribute("data-copiar-fb"), aparte = f.target === "_blank";
    var fin = function (ok) {
      avisar(ok ? "Mensaje copiado: pégalo si no aparece escrito"
                : "No se pudo copiar: mantén presionado el mensaje de abajo, cópialo y vuelve a tocar", !ok);
      if (aparte) return;
      f.dataset.copiado = "1";  // el 2.º toque sigue aunque no se copie
      if (ok) setTimeout(function () { f.submit(); }, 500);
    };
    if (!aparte) e.preventDefault();  // en otra pestaña se deja salir ya (si no, el navegador bloquea la ventana)
    if (navigator.clipboard && window.isSecureContext) navigator.clipboard.writeText(t).then(function () { fin(true); }, function () { fin(copiarViejo(t)); });
    else fin(copiarViejo(t));
  });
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
  var anuncio = dialog.querySelector("[data-tour-anuncio]");
  // Claude 01-12-2026: la portada del 30-11 ya no tiene el carrusel de fichas (#car-recientes); los pasos señalan
  // los atajos, «Publicar» (cabecera en PC, botón (+) en celular) y la cuenta. Un solo selector visible por paso.
  // Claude 26-11-2026 (council UX + marca): cada texto usa las palabras que se ven en pantalla y cada paso
  // ilumina lo que nombra. `ancla: "abajo"`: en celular, si no cabe entero, se ve su parte de abajo.
  var PASOS = {
    cuenta: [
      // Claude 27-11-2026 (Percy: «primero crear una cuenta»): 2 pasos en el orden real. El tipo se elige una sola
      // vez, en Bienvenida, justo después de crear la cuenta (antes había un paso «Elige qué haces» sin nada que marcar).
      { para: "Crear mi cuenta", titulo: "Crea tu cuenta", texto: "Toca «Crear», arriba. Tu cuenta es gratis: solo tu celular y una contraseña.", sel: '[data-tour="crear-cuenta"]', alt: '[data-tour="entrar"]' },
      { para: "Crear mi cuenta", titulo: "Son 3 pasos cortos", texto: "1) Tu cuenta. 2) Qué haces y tu nombre. 3) Lo básico: tu zona, tu oficio o tu pedido. Todo gratis.", sel: '[data-tour="crear-cuenta"]', alt: '[data-tour="entrar"]', cta: "Crear cuenta gratis", ir: "/cuenta/crear-cuenta/?next=/cuenta/bienvenida/" }
    ],
    buscar: [
      { para: "Buscar información", titulo: "Escribe lo que necesitas", texto: "Polos, bordado, Gamarra… Escribe una palabra y toca Buscar. Verás fichas reales con foto, zona y WhatsApp.", sel: '[data-tour="buscar"]' },
      { para: "Buscar información", titulo: "O entra por un atajo", texto: "Toca «Busco trabajo», «Busco taller», «Busco personal» o «Publicar aviso». Cada ficha dice qué hace, dónde está y cómo contactar.", sel: ".atajos", alt: '[data-tour="taller"]', cta: "Entendido" }
    ],
    chamba: [
      { para: "Busco trabajo", titulo: "Estos talleres buscan personal", texto: "Cada post-it dice el oficio, cuándo lo publicó y cómo comunicarte. Tócalo para ver el anuncio completo.", sel: ".pizarra-lista .cartel", alt: '[data-tour="chamba"]' },
      { para: "Busco trabajo", titulo: "Escríbeles o deja que te encuentren", texto: "Si el post-it dice «WhatsApp», le hablas al toque. Si no, crea tu perfil gratis con tu oficio y los talleres te escriben.", sel: ".pizarra-lista .cartel-wa", alt: '[data-tour="chamba"]', cta: "Ver quién contrata", ir: "/talleres/?personal=1" }
    ],
    taller: [
      { para: "Busco taller", titulo: "Entra por «Busco taller»", texto: "Verás talleres reales: qué hacen, en qué zona están y cuándo anunciaron. Toca uno para ver sus fotos, reseñas y escribirle.", sel: '[data-tour="taller"]' },
      { para: "Busco taller", titulo: "¿No tiene WhatsApp o no lo encuentras?", texto: "Publica gratis lo que necesitas (prenda, cantidad y fecha) y los talleres te escriben por ChambaTex.", sel: '[data-tour="publicar"]', cta: "Publicar mi pedido", ir: "/avisos/nuevo/" }
    ],
    servicio: [
      { para: "Busco servicio", titulo: "Entra por «Servicios»", texto: "Bordado, estampado, corte, ojal y botón… Cada ficha dice qué hace, la zona y cuándo anunció. Toca una para ver más.", sel: '[data-tour="mas-servicios"]' },
      { para: "Busco servicio", titulo: "¿No tiene WhatsApp?", texto: "Publica tu pedido gratis y los servicios te escriben. Cotizas y cierras el trato con una propuesta.", sel: '[data-tour="publicar"]', cta: "Publicar mi pedido", ir: "/avisos/nuevo/" }
    ],
    publicar: [
      { para: "Publicar aviso", titulo: "Tu aviso, gratis y en un minuto", texto: "Pide personal, un taller o un servicio. Tienes 1 aviso gratis activo a la vez.", sel: '[data-tour="publicar"]' },
      { para: "Publicar aviso", titulo: "Te escriben por ChambaTex", texto: "Las respuestas llegan a Mensajes, en tu cuenta. Ahí ves la ficha de quien te escribe y contestas sin dar tu número.", sel: '.bottom [data-tour="cuenta"]', alt: '[data-tour="cuenta"], [data-tour="entrar"]', cta: "Crear mi aviso", ir: "/avisos/nuevo/" }
    ],
    ficha: [
      { para: "Mi ficha", titulo: "Pon una foto o tu logo", texto: "Es lo primero que ve la gente. Toca «Subir foto o logo»; si no tienes, usa el botón de al lado para cambiar tu dibujo hasta que te guste.", sel: '[data-tour="ficha-foto"] .avatar-pick', alt: '[data-tour="ficha-foto"]', ancla: "abajo" },
      { para: "Mi ficha", titulo: "Elige tu zona", texto: "Tu nombre ya está puesto (cámbialo si quieres). Con la zona te encuentran quienes buscan cerca.", sel: '[data-tour="ficha-datos"]' },
      { para: "Mi ficha", titulo: "Guarda y mira cómo te ven", texto: "Las prendas y «Completa tu ficha» son opcionales: puedes llenarlos después. Toca el botón azul «Guardar» y tu ficha sale en las búsquedas; luego puedes destacarla con un plan.", sel: '[data-tour="ficha-guardar"]', cta: "Entendido" }
    ],
    verificar: [
      { para: "Confirmar celular", titulo: "Confirma por WhatsApp", texto: "Toca el botón verde y mándanos el mensaje desde tu celular. El equipo lo confirma y te avisa por el mismo chat. Sin esto no puedes publicar ni chatear.", sel: ".verificar-card .btn-wa", cta: "Entendido" }
    ]
  };
  var ruta = null, paso = 0, ultimo = null, activo = true, journey = "", cerro = false;

  function marcado(j) { try { return localStorage.getItem("chambatex-onboarding-" + j + "-v1") === "1"; } catch (e) { return false; } }
  function marcar() {
    try {
      if (journey) localStorage.setItem("chambatex-onboarding-" + journey + "-v1", "1");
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
  function aviso(txt) {
    var zona = document.querySelector(".toasts");
    if (!zona) return;
    var t = document.createElement("div");
    t.className = "toast toast-js";
    t.innerHTML = '<i class="ph ph-book-open-text" aria-hidden="true"></i><span></span>';
    t.querySelector("span").textContent = txt;
    zona.appendChild(t);
    setTimeout(function () { t.classList.add("saliendo"); setTimeout(function () { t.remove(); }, 300); }, 4200);
  }
  function pintarToggle() {
    var b = document.getElementById("onboarding-toggle");
    if (b) {
      b.setAttribute("aria-pressed", activo ? "true" : "false");
      b.setAttribute("data-estado", activo ? "sí" : "no");
      b.classList.toggle("apagado", !activo);
    }
    document.documentElement.setAttribute("data-onboarding", activo ? "1" : "0");
    document.body.setAttribute("data-onboarding", activo ? "1" : "0");
  }
  function elegir() {
    journey = ""; ruta = null; paso = 0;
    dialog.removeAttribute("data-paso"); dialog.removeAttribute("data-sin-objetivo"); marcarObjetivo(null);
    caja.classList.remove("tour-caja-arriba");
    panelElegir.hidden = false; panelPasos.hidden = true;
    foco.style.opacity = "";
    modoCaja();
  }
  // Celular y tableta vertical (<900 px): caja pegada abajo. Escritorio: caja al lado del objeto.
  function modoCaja() {
    caja.classList.toggle("tour-caja-movil", esMovil());
    if (!esMovil()) caja.classList.remove("tour-caja-arriba");
    caja.style.left = ""; caja.style.top = "";
  }
  // Espacio extra al pie mientras la guía está abierta en celular: así la página siempre puede subir lo
  // suficiente para que el objeto no quede bajo la caja (council QA 26-11-2026).
  function espacioPie(on) {
    document.body.style.paddingBottom = on && esMovil() ? (caja.offsetHeight + 24) + "px" : "";
  }
  function enfocar() {
    try { titulo.focus({ preventScroll: true }); } catch (e) { titulo.focus(); }
  }
  // Claude 26-11-2026 (Percy: «que los cuadros no tapen lo que muestra la guía; si hace falta, scroll»).
  // Celular: la caja va abajo pegada al borde y la página se desplaza para que el objeto quede entero
  // entre la cabecera y la caja. Si es más alto que ese hueco, se ve su parte importante (arriba, o abajo
  // si el paso dice `ancla: "abajo"`, p. ej. una tarjeta cuya info está al pie). Si la página ya no puede
  // bajar más, la caja sube arriba. Escritorio: la caja va al costado libre, o debajo/encima.
  function esMovil() { return window.innerWidth < 900; }
  function altoCabecera() {
    var h = document.querySelector("header.top");
    return h ? Math.max(0, Math.round(h.getBoundingClientRect().bottom)) : 64;
  }
  function marcarObjetivo(el) {  // el objeto que señala el paso queda marcado (pruebas y estilos)
    var previo = document.querySelector("[data-tour-activo]");
    if (previo && previo !== el) previo.removeAttribute("data-tour-activo");
    if (el) el.setAttribute("data-tour-activo", "");
  }
  function pasoActual() { return (ruta && PASOS[ruta] && PASOS[ruta][paso]) || {}; }
  function traer(objetivo, conFoco) {
    var carrusel = objetivo.closest ? objetivo.closest("#car-recientes") : null;
    if (carrusel) {
      var cr = carrusel.getBoundingClientRect(), rr = objetivo.getBoundingClientRect();
      carrusel.scrollLeft += rr.left - cr.left - 8;
    }
    var movil = esMovil(), H = window.innerHeight;
    if (movil) { caja.classList.add("tour-caja-movil"); caja.classList.remove("tour-caja-arriba"); caja.style.left = ""; caja.style.top = ""; }
    espacioPie(true);
    var r = objetivo.getBoundingClientRect();
    var fijo = objetivo.closest && objetivo.closest("header.top");
    if (!fijo) {
      var hdr = altoCabecera(), y;
      if (movil) {
        var libre = H - hdr - (caja.offsetHeight || 260) - 36;
        if (r.height > libre && pasoActual().ancla === "abajo") y = r.bottom + window.pageYOffset - (hdr + 12 + libre);
        else y = r.top + window.pageYOffset - hdr - 12;
      } else if (r.height > H - hdr - 48) {
        y = r.top + window.pageYOffset - hdr - 12;
      } else {
        y = r.top + window.pageYOffset - (H - r.height) / 2;
      }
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
    var W = window.innerWidth, H = window.innerHeight, movil = esMovil();
    var enCabecera = !!(el.closest && el.closest("header.top"));  // si no está en la cabecera, el marco no la pisa
    var hdr = altoCabecera();
    var arriba = enCabecera ? 4 : hdr + 4, abajo = 12, altoC = caja.offsetHeight || 220;
    if (movil) {
      caja.classList.add("tour-caja-movil"); caja.style.left = ""; caja.style.top = "";
      // La página no pudo bajar más y el objeto quedaría bajo la caja: la caja sube.
      var subir = !enCabecera && r.bottom > H - altoC - 24 && r.top - hdr >= altoC + 24;
      caja.classList.toggle("tour-caja-arriba", subir);
      if (subir) arriba = hdr + altoC + 20; else abajo = altoC + 20;
    }
    var w = Math.min(r.width + 16, W - 16);
    var h = Math.min(r.height + 16, Math.max(48, H - arriba - abajo));
    var x = r.left + r.width / 2, y = r.top + r.height / 2;
    x = Math.max(w / 2 + 8, Math.min(W - w / 2 - 8, x));
    y = Math.max(arriba + h / 2, Math.min(H - abajo - h / 2, y));
    foco.style.left = x + "px";
    foco.style.top = y + "px";
    foco.style.width = w + "px";
    foco.style.height = h + "px";
    if (movil) return;
    caja.classList.remove("tour-caja-movil", "tour-caja-arriba");
    var ancho = caja.offsetWidth || 360, alto = caja.offsetHeight || 220, cx, cy;
    var derecha = W - r.right, izquierda = r.left;
    if (!enCabecera && (derecha >= ancho + 48 || izquierda >= ancho + 48)) {  // al costado libre, para no tapar lo que se señala
      cx = derecha >= izquierda ? r.right + 24 + ancho / 2 : r.left - 24 - ancho / 2;
      cy = r.top + r.height / 2;
    } else {
      cx = Math.max(ancho / 2 + 12, Math.min(W - ancho / 2 - 12, r.left + r.width / 2));
      cy = r.bottom + alto / 2 + 24;
      if (cy + alto / 2 > H - 12) cy = r.top - alto / 2 - 24;
    }
    var tope = alto + hdr + 20 <= H ? hdr + 8 : 12;  // la caja no pisa la cabecera si cabe debajo de ella
    cy = Math.max(alto / 2 + tope, Math.min(H - alto / 2 - 12, cy));
    caja.style.left = cx + "px"; caja.style.top = cy + "px";
  }
  function mostrar(i, focoTitulo) {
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
    for (var k = 0; k < puntos.length; k++) { puntos[k].classList.toggle("actual", k === paso); puntos[k].hidden = k >= lista.length; }
    para.textContent = p.para; titulo.textContent = p.titulo; texto.textContent = p.texto;    var ultimoPaso = paso === lista.length - 1;
    botonTexto.textContent = ultimoPaso ? (p.cta || "Empezar") : "Siguiente";
    var flecha = boton.querySelector("i");
    if (flecha) flecha.hidden = ultimoPaso && !p.ir;  // «Entendido» solo cierra: sin flecha de ir a otra página
    var volverASiguiente = atras.contains(document.activeElement) && paso === 0;
    atras.hidden = paso === 0;
    if (volverASiguiente) boton.focus();
    if (anuncio) anuncio.textContent = num.textContent + ". " + p.titulo + ". " + p.texto;
    var objetivo = visible(p.sel) || (p.alt && visible(p.alt));
    dialog.toggleAttribute("data-sin-objetivo", !objetivo);
    marcarObjetivo(objetivo);
    caja.classList.remove("tour-caja-arriba");
    if (objetivo) {
      foco.style.opacity = "";
      traer(objetivo, focoTitulo);
    } else {
      foco.style.opacity = "0";
      modoCaja();
      if (focoTitulo) enfocar();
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
    mostrar(0, true);
    avisar("inicio");
  }
  function abrir() {
    if (!dialog.open) dialog.showModal();
    elegir();
    var nota = dialog.querySelector("[data-tour-nota]");
    if (nota) {
      var visibles = 0, caps = dialog.querySelectorAll(".tour-capitulo");
      for (var i = 0; i < caps.length; i++) if (caps[i].offsetParent) visibles++;
      nota.textContent = visibles + (visibles === 1 ? " guía" : " guías") + " y 4 atajos";
    }
    // Con sesión no se habla de crear la cuenta y las guías se numeran desde 1 (council UX 26-11-2026).
    var conCuenta = document.body.getAttribute("data-autenticado") === "1";
    var tt = dialog.querySelector(".tour-elegir .tour-titulo"), tx = dialog.querySelector(".tour-elegir .tour-texto");
    if (tt && tx) {
      if (!tt.dataset.original) { tt.dataset.original = tt.textContent; tx.dataset.original = tx.textContent; }
      tt.textContent = conCuenta ? "¿Qué quieres aprender?" : tt.dataset.original;
      tx.textContent = conCuenta ? "Elige una guía corta o entra directo a lo que buscas." : tx.dataset.original;
    }
    var n = 0, caps2 = dialog.querySelectorAll(".tour-capitulo");
    for (var k = 0; k < caps2.length; k++) {
      var c = caps2[k].querySelector(".tour-capitulo-num");
      if (c && caps2[k].offsetParent) c.textContent = String(++n);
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
      aviso(activo ? "Guías prendidas. Te las mostramos al entrar a cada sección." :
        "Guías apagadas. Para verlas otra vez, abre la Ayuda de arriba.");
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
    if (b && PASOS[b.getAttribute("data-ruta")] && dialog.contains(b)) {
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
    else if (e.target.closest("[data-tour-atras]")) mostrar(paso - 1, false);
    else if (e.target.closest("[data-tour-siguiente]")) {
      var p = PASOS[ruta] && PASOS[ruta][paso];
      if (paso === PASOS[ruta].length - 1) {
        avisar("final"); marcar(); cerro = true;
        if (p && p.ir) window.location.href = p.ir; else dialog.close();
      } else mostrar(paso + 1, false);
    }
  });
  dialog.addEventListener("close", function () {
    if (!cerro) { avisar("cerrar"); marcar(); } else cerro = false;
    var volver = ultimo && ultimo !== document.body && ultimo.getClientRects().length ? ultimo :
      (document.querySelector(".top-actions [data-ayuda-abrir]") || document.getElementById("contenido"));
    if (volver) volver.focus();
    ultimo = null;
    document.body.setAttribute("data-onboarding-journey", "");
    marcarObjetivo(null);
    espacioPie(false);
  });
  // Council QA 26-11-2026: al desplazar la página con la guía abierta, el marco y la caja siguen al objeto
  // (sin volver a desplazar). Al girar o cambiar de tamaño se recalcula el modo de la caja; solo se vuelve a
  // desplazar si cambió entre celular y escritorio. No se escucha el zoom de pellizco, para no pelear con él.
  var tamanioPendiente = 0, eraMovil = esMovil();
  function objetivoActual() {
    var pp = pasoActual();
    return visible(pp.sel) || (pp.alt && visible(pp.alt)) || null;
  }
  function recolocar() {
    if (!dialog.open) return;
    cancelAnimationFrame(tamanioPendiente);
    tamanioPendiente = requestAnimationFrame(function () {
      var cambio = eraMovil !== esMovil(); eraMovil = esMovil();
      if (!ruta || panelPasos.hidden) { modoCaja(); return; }
      var objetivo = objetivoActual();
      dialog.toggleAttribute("data-sin-objetivo", !objetivo);
      marcarObjetivo(objetivo);
      if (!objetivo) { foco.style.opacity = "0"; modoCaja(); return; }
      foco.style.opacity = "";
      if (cambio) traer(objetivo, false); else colocar(objetivo);
    });
  }
  window.addEventListener("resize", recolocar);
  window.addEventListener("scroll", function () { if (dialog.open && ruta) recolocar(); }, { passive: true });

  // La portada queda disponible en la primera visita. La guía se abre a pedido o al continuar un paso iniciado.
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
  // Claude 06-12-2026 (Percy: «post-its con esos datos nada más para que existan más post-its»): el servidor manda 7
  // visibles; con post-its chicos caben más: hasta 12 en escritorio y 9 en celular, sacados de la reserva.
  // Percy 14-12-2026: en escritorio cabía una fila más: 4 filas (escritorio) o 3 (celular) × las columnas reales.
  var escritorio = window.matchMedia && matchMedia("(min-width: 700px)").matches;
  var columnas = Math.max(1, getComputedStyle(lista).gridTemplateColumns.split(" ").length);
  var meta = columnas * (escritorio ? 4 : 3);
  while (reserva && lista.children.length < meta && reserva.content.firstElementChild) {
    lista.appendChild(reserva.content.firstElementChild);
  }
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
  var form = document.querySelector(".form-bienvenida");
  if (!form) return;
  var pasos = document.querySelector("[data-bi-pasos]");  // solo en el alta (cuenta nueva)
  var items = pasos ? pasos.querySelectorAll("[data-bi-paso]") : [];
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
  // Claude 27-11-2026: en el alta esta pantalla es el paso 2 de 3 (la cuenta ya está hecha). Al enviar pasa al paso 3,
  // que tiene su propia pantalla: ya no se abre la guía de Mi ficha encima.
  try { localStorage.removeItem("chambatex-rol-elegido"); } catch (e) {}
  pintarReplay();
})();

/* Claude 27-11-2026: el oficio principal no se repite entre las etiquetas «¿Haces otros oficios?» (paso 3 y Mi ficha). */
(function () {
  "use strict";
  var grupo = document.querySelector("div.oficios-extra");
  var formulario = grupo && grupo.closest("form");
  var principal = formulario && formulario.querySelector('select[name="especialidad"]');
  if (!principal) return;
  function actualizar() {
    grupo.querySelectorAll('input[name="otros_oficios"]').forEach(function (op) {
      var mismo = op.value === principal.value;
      /* council 27-11-2026: si deja de ser el principal, vuelve como estaba (no se pierde lo que marcó) */
      if (mismo && !op.disabled) { op.dataset.estaba = op.checked ? "1" : "0"; op.checked = false; }
      if (!mismo && op.disabled && op.dataset.estaba) { op.checked = op.dataset.estaba === "1"; }
      op.disabled = mismo;
      var et = op.closest("label");
      if (et) et.hidden = mismo;
    });
  }
  principal.addEventListener("change", actualizar);
  actualizar();
})();

/* Claude 27-11-2026 (council UX): listas largas (prendas y filtros) muestran 6 y «Ver N más»; lo ya elegido siempre se ve. */
(function () {
  "use strict";
  var VISIBLES = 6;
  document.querySelectorAll("div.checks.tags-prenda:not(.oficios-extra), .lista-larga:not([data-plegado-propio])").forEach(function (grupo) {
    var etiquetas = Array.prototype.slice.call(grupo.querySelectorAll(":scope > label"));
    if (etiquetas.length <= VISIBLES + 2) return;
    var plegables = etiquetas.filter(function (et, i) {
      var input = et.querySelector("input");
      return i >= VISIBLES && !(input && input.checked);
    });
    if (!plegables.length) return;
    var boton = document.createElement("button");
    boton.type = "button";
    boton.className = "tags-mas";
    var abierto = false;
    function pintar() {
      plegables.forEach(function (et) { et.hidden = !abierto; });
      boton.setAttribute("aria-expanded", abierto ? "true" : "false");
      boton.innerHTML = (abierto ? "Ver menos" : "Ver " + plegables.length + " más") + ' <i class="ph ph-caret-down" aria-hidden="true"></i>';
    }
    boton.addEventListener("click", function () {
      abierto = !abierto;
      if (!abierto) {  /* lo que marcó mientras estaba abierto no se esconde */
        plegables = plegables.filter(function (et) {
          var x = et.querySelector("input");
          if (x && x.checked) { et.hidden = false; return false; }
          return true;
        });
      }
      pintar();
      if (abierto && plegables[0]) { var primera = plegables[0].querySelector("input"); if (primera) primera.focus(); }
    });
    pintar();
    grupo.appendChild(boton);
  });
})();

/* Claude 27-11-2026: si llegas desde el mural (#aviso-N), resalta y enfoca ese aviso (ya viene abierto). */
(function () {
  "use strict";
  function abrir() {
    if (!/^#aviso-\d+$/.test(location.hash)) return;
    var li = document.getElementById(location.hash.slice(1));
    var tarjeta = li && li.querySelector("article.lead-fila");
    if (!tarjeta) return;
    document.querySelectorAll(".avisos-mini li.lead-abierto-mural").forEach(function (otro) { otro.classList.remove("lead-abierto-mural"); });
    li.classList.add("lead-abierto-mural");
    setTimeout(function () { tarjeta.focus({ preventScroll: true }); }, 60);
  }
  abrir();
  window.addEventListener("hashchange", abrir);
})();

/* Claude 27-11-2026 (Percy: Vendo / Busco comprar): un campo con data-mostrar-si="tipo=venta,compra;categoria=maquina"
   se ve solo si se cumplen todas las condiciones. Sin JS se ven todos los campos y el servidor ignora los que no tocan. */
(function () {
  var campos = document.querySelectorAll("[data-mostrar-si]");
  if (!campos.length) return;
  var form = campos[0].closest("form");
  function valor(nombre) {
    var els = form.querySelectorAll('[name="' + nombre + '"]');
    for (var i = 0; i < els.length; i++) {
      var el = els[i];
      if ((el.type === "radio" || el.type === "checkbox")) { if (el.checked) return el.value; }
      else return el.value;
    }
    return "";
  }
  function aplicar() {
    campos.forEach(function (c) {
      var ok = c.getAttribute("data-mostrar-si").split(";").every(function (regla) {
        var p = regla.split("="), vale = valor(p[0]);
        return p[1].split(",").indexOf(vale) !== -1;
      });
      c.hidden = !ok;
    });
  }
  form.addEventListener("change", aplicar);
  aplicar();
})();

/* Claude 27-11-2026: en el celular la fila de pestañas (Talleres, Personal, Servicios, Máquinas…) se desliza; la pestaña
   activa quedaba fuera de la vista. Se centra sola al cargar, sin mover la página. */
(function () {
  var activa = document.querySelector(".tabs [aria-current='page'], .pills-tipos [aria-current='page']");
  if (!activa) return;
  var fila = activa.parentElement;
  if (fila.scrollWidth <= fila.clientWidth) return;
  fila.scrollLeft = activa.offsetLeft - (fila.clientWidth - activa.offsetWidth) / 2;
})();

/* Claude 27-11-2026 (Percy: «aprovechar los laterales para los filtros» + council UI/UX/a11y).
   Un solo formulario de filtros (#form-filtros): en escritorio vive en la barra lateral y se aplica al marcar SIN
   recargar (se cambian los resultados y la URL; el foco se queda en la casilla y se anuncia «N resultados»).
   En el celular se mueve a la hoja «Filtros» y se aplica con «Ver N». Sin JS, la barra lateral funciona como form GET. */
(function () {
  var form = document.querySelector("form[data-en-vivo]");
  var lateral = document.querySelector("[data-filtros-lateral]");
  var hoja = document.querySelector("[data-filtros-movil]");
  var vivo = document.getElementById("conteo-vivo");
  // «Ordenar» (select): se aplica al elegir
  document.querySelectorAll("select[data-autoenviar]").forEach(function (s) {
    s.addEventListener("change", function () { s.form.requestSubmit ? s.form.requestSubmit() : s.form.submit(); });
  });
  if (!form || !lateral || !hoja) return;
  document.documentElement.classList.add("js-filtros");
  var ancho = matchMedia("(min-width:1100px)");
  function ubicar() {
    var destino = ancho.matches ? lateral : hoja;
    if (form.parentElement !== destino) destino.appendChild(form);
    if (ancho.matches) { var d = document.getElementById("dlg-filtros"); if (d && d.open) d.close(); }
  }
  ubicar();
  if (ancho.addEventListener) ancho.addEventListener("change", ubicar); else ancho.addListener(ubicar);

  var resultados = document.querySelector("[data-resultados]");
  var timer, pedido = 0;
  function decir(t) { if (!vivo) return; vivo.textContent = ""; setTimeout(function () { vivo.textContent = t; }, 60); }
  function aplicar() {
    var datos = new URLSearchParams();
    new FormData(form).forEach(function (v, k) { if (v !== "" && k !== "pagina") datos.append(k, v); });  // URL limpia
    var url = form.action + (datos.toString() ? "?" + datos.toString() : "");
    var n = ++pedido;
    resultados.setAttribute("aria-busy", "true");
    fetch(url, { headers: { "X-Requested-With": "fetch" }, credentials: "same-origin" })
      .then(function (r) { return r.ok ? r.text() : Promise.reject(); })
      .then(function (html) {
        if (n !== pedido) return;  // llegó una respuesta vieja: se ignora
        var doc = new DOMParser().parseFromString(html, "text/html");
        var nuevo = doc.querySelector("[data-resultados]");
        if (!nuevo) { location.href = url; return; }
        resultados.innerHTML = nuevo.innerHTML;
        // Claude 07-12-2026: si cambiaron las opciones (p. ej. Avisos: al elegir «Insumos» se van Marca y Tipo de máquina),
        // se rearma el panel y el foco vuelve a la misma casilla; si no, solo se cambian los números (el foco no se mueve)
        // (la firma compara el CONJUNTO de opciones, no su orden: los números cambian el orden)
        var firma = function (f) { return Array.prototype.map.call(f.querySelectorAll("input[type=checkbox],input[type=radio]"), function (i) { return i.name + "=" + i.value; }).sort().join("&"); };
        var formNuevo = doc.querySelector("#form-filtros");
        if (formNuevo && firma(formNuevo) !== firma(form)) {
          var act = document.activeElement, clave = act && form.contains(act) && act.name ? [act.name, act.value] : null;
          var abiertas = Array.prototype.map.call(form.querySelectorAll(".lista-larga.abierta"), function (l) { return l.id; });
          form.innerHTML = formNuevo.innerHTML;
          abiertas.forEach(function (id) {
            var l = document.getElementById(id); if (!l) return;
            l.classList.add("abierta");
            var b = form.querySelector('[data-mas-opciones][aria-controls="' + id + '"]');
            if (b) { b.setAttribute("aria-expanded", "true"); b.querySelector("span").textContent = "Ver menos"; }
          });
          if (clave) {
            var vuelve = form.querySelector('input[name="' + clave[0] + '"][value="' + CSS.escape(clave[1]) + '"]');
            if (vuelve && !vuelve.offsetParent) {  // quedó dentro de «Ver más» cerrado: se abre su lista
              var lista = vuelve.closest(".lista-larga"), bm = lista && form.querySelector('[data-mas-opciones][aria-controls="' + lista.id + '"]');
              if (bm) bm.click();
            }
            if (vuelve && vuelve.offsetParent) vuelve.focus(); else { var leg = form.querySelector("legend"); if (leg) { leg.tabIndex = -1; leg.focus(); } }
          }
        }
        // conteos de cada opción, sin reemplazar el formulario (el foco sigue en la casilla)
        doc.querySelectorAll("#form-filtros input").forEach(function (inp) {
          var mio = form.querySelector('input[name="' + inp.name + '"][value="' + CSS.escape(inp.value) + '"]');
          if (!mio) return;
          var lbl = mio.closest(".opcion"), lblNuevo = inp.closest(".opcion");
          if (!lbl || !lblNuevo) return;
          var n1 = lbl.querySelector("[data-n]"), n2 = lblNuevo.querySelector("[data-n]");
          if (n1 && n2) n1.innerHTML = n2.innerHTML;
          lbl.classList.toggle("cero", lblNuevo.classList.contains("cero"));
        });
        var cabNueva = doc.querySelector(".filtros-cab"), cab = document.querySelector(".filtros-cab");
        if (cabNueva && cab) cab.innerHTML = cabNueva.innerHTML;
        history.replaceState(null, "", url);
        var titulo = resultados.querySelector("#t-resultados");
        decir(titulo ? titulo.textContent.trim() : "Resultados actualizados");
        resultados.querySelectorAll("select[data-autoenviar]").forEach(function (s) {
          s.addEventListener("change", function () { s.form.requestSubmit ? s.form.requestSubmit() : s.form.submit(); });
        });
        // si la persona había bajado, vuelve al inicio de los resultados (sin animación si pidió menos movimiento)
        var top = resultados.getBoundingClientRect().top;
        if (top < 0) window.scrollBy({ top: top - 80, behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
      })
      .catch(function () { location.href = url; })
      .then(function () { resultados.removeAttribute("aria-busy"); });
  }
  form.addEventListener("change", function () {
    if (!ancho.matches) return;  // en el celular se aplica con «Ver N» (conteo en vivo de arriba)
    clearTimeout(timer);
    timer = setTimeout(aplicar, 500);
  });
  form.addEventListener("submit", function (e) {
    var d = document.getElementById("dlg-filtros");
    if (ancho.matches) { e.preventDefault(); clearTimeout(timer); aplicar(); return; }
    if (d && d.open) d.close();  // en el celular se navega normal; se cierra antes para no dejar la hoja abierta al volver
  });
})();

/* Claude 07-12-2026: filtros de Avisos, «Ver N más» en grupos largos (delegado: el panel se puede rearmar). */
document.addEventListener("click", function (e) {
  var b = e.target.closest && e.target.closest("[data-mas-opciones]");
  if (!b) return;
  var lista = document.getElementById(b.getAttribute("aria-controls"));
  if (!lista) return;
  var abierto = lista.classList.toggle("abierta");
  b.setAttribute("aria-expanded", abierto ? "true" : "false");
  b.querySelector("span").textContent = abierto ? "Ver menos" : b.dataset.texto;
  if (abierto) { var primero = lista.querySelector(".opcion-extra input"); if (primero) primero.focus(); }
});

/* Claude 28-11-2026: Máquinas, «Ver los N tipos» (los mosaicos de tipo se pliegan en escritorio). Delegado: los resultados
   se reemplazan sin recargar al marcar un filtro y el botón nuevo debe seguir funcionando. */
document.addEventListener("click", function (e) {
  var b = e.target.closest && e.target.closest("[data-mas-tipos]");
  if (!b) return;
  var ul = b.closest("ul");
  var abierto = ul.classList.toggle("abierto");
  b.setAttribute("aria-expanded", abierto ? "true" : "false");
  var txt = b.querySelector(".maq-mosaico-txt");
  if (!b.dataset.texto) b.dataset.texto = txt.textContent;
  txt.textContent = abierto ? "Ver menos" : b.dataset.texto;
  if (abierto) { var primero = ul.querySelector(".maq-extra a"); if (primero) primero.focus(); }
});

/* Claude 30-11-2026 (Percy «si»): ayuda tipo chat. Botones rápidos, respuestas cortas con botón y WhatsApp humano. */
(function () {
  "use strict";
  var dlg = document.getElementById("ayuda-chambatex");
  var datosEl = document.getElementById("ayuda-datos");
  if (!dlg || !datosEl) return;
  var datos;
  try { datos = JSON.parse(datosEl.textContent); } catch (e) { return; }
  var chat = dlg.querySelector("[data-ayuda-chat]");
  var rapidas = dlg.querySelector("[data-ayuda-rapidas]");
  var form = dlg.querySelector("[data-ayuda-form]");
  var input = form.querySelector("input");
  var iniciado = false;

  // primero lo que más le sirve a cada tipo de usuario
  var orden = { maquinista: ["chamba"], taller: ["clientes"], proveedor: ["clientes"], cliente: ["taller"], marca: ["taller"] };
  var temas = datos.temas.slice();
  (orden[datos.rol] || []).reverse().forEach(function (id) {
    var i = temas.findIndex(function (t) { return t.id === id; });
    if (i > 0) temas.unshift(temas.splice(i, 1)[0]);
  });

  function burbuja(texto, quien, acciones, id) {
    var b = document.createElement("div"), fila = null;
    if (id) b.id = id;
    b.className = "ayuda-msg ayuda-" + quien;
    var p = document.createElement("p");
    p.textContent = texto;
    b.appendChild(p);
    if (acciones && acciones.length) {
      fila = document.createElement("div");
      fila.className = "ayuda-acciones";
      acciones.forEach(function (a) {
        var l = document.createElement("a");
        l.className = "btn btn-primary";
        l.href = a[1];
        l.textContent = a[0];
        fila.appendChild(l);
      });
      b.appendChild(fila);
    }
    chat.appendChild(b);
    chat.scrollTop = chat.scrollHeight;
    var act = document.activeElement;
    if (fila && dlg.open && act && (act === input || act.classList.contains("ayuda-pill"))) fila.firstChild.focus();
  }
  function responder(tema) {
    burbuja(tema.boton, "yo");
    setTimeout(function () { burbuja(tema.respuesta, "bot", tema.acciones); }, 250);
  }
  function plano(t) { return (t || "").toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, ""); }
  function buscar(texto) {
    // palabras completas: «mal» no debe saltar con «normal», ni «recta» con «correcta»
    var q = " " + plano(texto).replace(/[^a-z0-9ñ]+/g, " ") + " ";
    var puntaje = temas.map(function (t) {
      var p = 0;
      t.claves.forEach(function (c) { var k = " " + plano(c) + " "; if (q.indexOf(k) !== -1) p += k.length; });
      return { t: t, p: p };
    }).filter(function (x) { return x.p > 0; }).sort(function (a, b) { return b.p - a.p; });
    return puntaje;
  }
  var VISIBLES = 6;
  function pintarRapidas(todas) {
    rapidas.innerHTML = "";
    (todas ? temas : temas.slice(0, VISIBLES)).forEach(function (t) {
      var b = document.createElement("button");
      b.type = "button";
      b.className = "pill ayuda-pill";
      b.textContent = t.boton;
      b.addEventListener("click", function () { responder(t); });
      rapidas.appendChild(b);
    });
    if (!todas && temas.length > VISIBLES) {
      var m = document.createElement("button");
      m.type = "button";
      m.className = "pill ayuda-pill ayuda-mas";
      m.textContent = "Más temas (" + (temas.length - VISIBLES) + ")";
      m.addEventListener("click", function () { pintarRapidas(true); var r = rapidas.children[VISIBLES]; if (r) r.focus(); });
      rapidas.appendChild(m);
    }
  }
  function abrir() {
    if (!iniciado) { burbuja(datos.saludo, "bot", null, "ayuda-saludo"); pintarRapidas(); iniciado = true; }
    if (typeof dlg.showModal === "function") { if (!dlg.open) dlg.showModal(); } else dlg.setAttribute("open", "");
    setTimeout(function () { var r = rapidas.querySelector("button"); (r || input).focus(); }, 60);
  }
  function cerrar() { if (dlg.open) dlg.close(); }

  document.addEventListener("click", function (e) {
    if (e.target.closest("[data-ayuda-abrir]")) { e.preventDefault(); abrir(); return; }
    if (e.target.closest("[data-ayuda-cerrar]")) { cerrar(); }
  });
  dlg.addEventListener("click", function (e) { if (e.target === dlg) cerrar(); });  // toque fuera de la caja
  form.addEventListener("submit", function (e) {
    e.preventDefault();
    var t = input.value.trim();
    if (!t) return;
    input.value = "";
    burbuja(t, "yo");
    var res = buscar(t);
    setTimeout(function () {
      if (!res.length) { burbuja(datos.no_entendi, "bot"); return; }
      if (res.length > 1 && res[1].p === res[0].p) {
        burbuja("¿Quisiste decir…?", "bot");
        var b = chat.lastChild, fila = document.createElement("div");
        fila.className = "ayuda-acciones";
        res.slice(0, 2).forEach(function (x) {
          var btn = document.createElement("button");
          btn.type = "button"; btn.className = "btn"; btn.textContent = x.t.boton;
          btn.addEventListener("click", function () { responder(x.t); });
          fila.appendChild(btn);
        });
        b.appendChild(fila); chat.scrollTop = chat.scrollHeight; fila.firstChild.focus();
        return;
      }
      burbuja(res[0].t.respuesta, "bot", res[0].t.acciones);
    }, 250);
  });
  if (location.hash === "#ayuda") abrir();
})();

/* Claude 01-12-2026 (revisión de onboarding): el campo de archivo del navegador decía «Choose File / No file chosen»
   según el idioma del teléfono y no se parecía al resto. Cada uno pasa a ser un botón «Elegir foto» con el nombre
   del archivo elegido. El input real sigue ahí (oculto a la vista, no al teclado ni al lector). */
(function () {
  "use strict";
  document.querySelectorAll('input[type="file"]').forEach(function (inp) {
    if (inp.classList.contains("sr-only") || inp.dataset.archivoListo) return;
    inp.dataset.archivoListo = "1";
    var esFoto = /image/.test(inp.getAttribute("accept") || "") || /foto|imagen|logo|captura|avatar/i.test(inp.name);
    var varios = inp.multiple;
    var esVideo = /video/.test(inp.getAttribute("accept") || "");  // 03-12-2026: video de la muestra
    var caja = document.createElement("div");
    caja.className = "archivo";
    var lab = document.createElement("label");
    lab.className = "btn archivo-btn";
    lab.setAttribute("for", inp.id || (inp.id = "archivo-" + Math.random().toString(36).slice(2, 8)));
    lab.innerHTML = '<i class="ph ' + (esVideo ? "ph-video-camera" : "ph-camera") + '" aria-hidden="true"></i><span></span>';
    lab.querySelector("span").textContent = esVideo ? "Elegir video" : esFoto ? (varios ? "Elegir fotos" : "Elegir foto") : "Elegir archivo";
    var nombre = document.createElement("span");
    nombre.className = "archivo-nombre";
    nombre.setAttribute("aria-live", "polite");
    var vacio = esVideo ? "Ningún video elegido" : esFoto ? "Ninguna foto elegida" : "Ningún archivo elegido";
    nombre.textContent = vacio;
    inp.parentNode.insertBefore(caja, inp);
    caja.appendChild(inp); caja.appendChild(lab); caja.appendChild(nombre);
    inp.classList.add("sr-only");
    inp.addEventListener("change", function () {
      var n = inp.files ? inp.files.length : 0;
      nombre.textContent = !n ? vacio : n === 1 ? inp.files[0].name : n + (esFoto ? " fotos elegidas" : " archivos elegidos");
    });
  });
})();


/* Claude 01-12-2026: filas deslizables (pestañas y píldoras) se desvanecen a la derecha solo mientras quede algo por ver. */
(function () {
  var filas = document.querySelectorAll(".tabs, .pills");
  if (!filas.length) return;
  function marcar(el) { el.classList.toggle("hay-mas", el.scrollWidth - el.clientWidth - el.scrollLeft > 4); }
  filas.forEach(function (el) {
    marcar(el);
    el.addEventListener("scroll", function () { marcar(el); }, { passive: true });
    el.addEventListener("focusin", function (e) { if (e.target.scrollIntoView) e.target.scrollIntoView({ inline: "nearest", block: "nearest" }); });
  });
  window.addEventListener("resize", function () { filas.forEach(marcar); }, { passive: true });
})();

/* Claude 01-12-2026 (Percy: «dentro de cada lead no me puedo mover al sgte que ya filtré» + «el filtro debe persistir,
   no borrarse al entrar y salir del lead»). La lista (con sus filtros, que viven en la URL) guarda en sessionStorage
   el orden de las fichas de la página. En la ficha: «Volver» regresa a ESA lista filtrada y aparece
   «‹ Anterior · N de M · Siguiente ›» (también con las flechas ← → del teclado). Al llegar a la última de la página,
   «Siguiente» trae la página que sigue de la misma búsqueda. */
(function () {
  var CLAVE = "chambatex-lista";
  function leer() { try { return JSON.parse(sessionStorage.getItem(CLAVE) || "null"); } catch (e) { return null; } }
  function grabar(d) { try { sessionStorage.setItem(CLAVE, JSON.stringify(d)); } catch (e) {} }
  function rutas(raiz) {
    var vistos = {}, salida = [];
    raiz.querySelectorAll(".grid a.card[href]").forEach(function (a) {
      var u = new URL(a.getAttribute("href"), location.href);
      if (u.origin !== location.origin || vistos[u.pathname]) return;
      vistos[u.pathname] = 1; salida.push(u.pathname);
    });
    return salida;
  }
  function sigPagina(raiz) {
    var a = raiz.querySelector('.paginacion a[rel="next"]');
    return a ? new URL(a.getAttribute("href"), location.href).href : "";
  }
  var resultados = document.querySelector("[data-resultados]");
  if (resultados) {  // página de lista
    var guardar = function () {
      var items = rutas(resultados);
      if (!items.length) return;
      var total = parseInt((resultados.querySelector("#t-resultados") || {}).textContent, 10) || 0;
      grabar({ lista: location.pathname + location.search, base: location.pathname, items: items,
               siguiente: sigPagina(resultados), total: total });
    };
    guardar();
    resultados.addEventListener("click", function (e) { if (e.target.closest && e.target.closest("a.card")) guardar(); }, true);
    if (window.MutationObserver) new MutationObserver(function () { setTimeout(guardar, 0); }).observe(resultados, { childList: true });
    return;
  }
  var volver = document.querySelector("a.back");
  var d = leer();
  if (!volver || !d || !d.items) return;
  var base = new URL(volver.getAttribute("href"), location.href).pathname;
  if (base !== d.base) return;  // vino de otra sección
  volver.setAttribute("href", d.lista);  // vuelve con los mismos filtros
  var i = d.items.indexOf(location.pathname);
  if (i < 0) return;
  var nav = document.createElement("nav");
  nav.className = "paginacion ficha-nav";
  nav.setAttribute("aria-label", "Recorrer los resultados de tu búsqueda");
  var ant = i > 0 ? d.items[i - 1] : "";
  var sig = i < d.items.length - 1 ? d.items[i + 1] : "";
  var hayMas = !sig && d.siguiente;
  var cuenta = (i + 1) + " de " + (d.total && d.total >= d.items.length ? d.total : d.items.length);
  nav.innerHTML =
    (ant ? '<a class="btn" rel="prev" href="' + ant + '"><i class="ph ph-caret-left" aria-hidden="true"></i>Anterior</a>'
         : '<span class="btn ficha-nav-off" aria-hidden="true"><i class="ph ph-caret-left"></i>Anterior</span>') +
    '<span class="muted small">' + cuenta + '</span>' +
    (sig || hayMas ? '<a class="btn" rel="next" href="' + (sig || d.siguiente) + '">Siguiente<i class="ph ph-caret-right" aria-hidden="true"></i></a>'
                   : '<span class="btn ficha-nav-off" aria-hidden="true">Siguiente<i class="ph ph-caret-right"></i></span>');
  // en PC, «Volver» y la barra en la misma fila; en el celular la barra baja (flex-wrap)
  var fila = document.createElement("div");
  fila.className = "ficha-top";
  volver.parentNode.insertBefore(fila, volver);
  fila.appendChild(volver); fila.appendChild(nav);
  var enlaceSig = nav.querySelector('a[rel="next"]');
  if (hayMas && enlaceSig) enlaceSig.addEventListener("click", function (e) {
    // trae la página siguiente de la misma búsqueda y abre su primera ficha (sin cuenta, la web pide entrar)
    e.preventDefault();
    fetch(d.siguiente, { credentials: "same-origin" }).then(function (r) {
      if (!r.ok || r.redirected) { location.href = r.url || d.siguiente; return null; }
      return r.text();
    }).then(function (html) {
      if (html == null) return;
      var doc = new DOMParser().parseFromString(html, "text/html");
      var nuevos = rutas(doc);
      if (!nuevos.length) { location.href = d.siguiente; return; }
      var u = new URL(d.siguiente);
      d.items = d.items.concat(nuevos.filter(function (p) { return d.items.indexOf(p) < 0; }));
      d.siguiente = sigPagina(doc); d.lista = u.pathname + u.search;
      grabar(d);
      location.href = nuevos[0];
    }).catch(function () { location.href = d.siguiente; });
  });
  document.addEventListener("keydown", function (e) {
    if (e.altKey || e.ctrlKey || e.metaKey || e.shiftKey) return;
    var t = e.target;
    if (t && (t.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName))) return;
    if (document.querySelector("dialog[open]")) return;
    var a = nav.querySelector(e.key === "ArrowLeft" ? 'a[rel="prev"]' : e.key === "ArrowRight" ? 'a[rel="next"]' : "x");
    if (a) { e.preventDefault(); a.click(); }
  });
})();

/* Percy 03-12-2026: fotos y video de la muestra en «Busco taller».
   1) Las fotos se achican en el celular antes de subir (Vercel corta envíos de más de 4.5 MB).
   2) En la nube el video sube directo a Supabase con un permiso firmado; el formulario solo manda la ruta. */
(function () {
  "use strict";
  function errorEn(input, texto) {
    var campo = input.closest(".field"); if (!campo) return;
    var e = campo.querySelector(".error-muestra");
    if (!texto) { if (e) e.remove(); input.removeAttribute("aria-invalid"); return; }
    if (!e) { e = document.createElement("span"); e.className = "error error-muestra"; e.setAttribute("role", "alert"); campo.appendChild(e); }
    e.innerHTML = '<i class="ph ph-warning-circle" aria-hidden="true"></i>'; e.appendChild(document.createTextNode(texto));
    input.setAttribute("aria-invalid", "true");
  }
  function estado(input, texto) {
    var campo = input.closest(".field"); if (!campo) return;
    var s = campo.querySelector(".estado-muestra");
    if (!s) { s = document.createElement("span"); s.className = "hint estado-muestra"; s.setAttribute("aria-live", "polite"); campo.appendChild(s); }
    s.textContent = texto || "";
  }
  function achicar(archivo, lado) {
    return new Promise(function (ok) {
      if (!/^image\//.test(archivo.type) || archivo.type === "image/gif") return ok(archivo);
      var url = URL.createObjectURL(archivo), img = new Image();
      img.onload = function () {
        var k = Math.min(1, lado / Math.max(img.width, img.height));
        var c = document.createElement("canvas"); c.width = Math.round(img.width * k); c.height = Math.round(img.height * k);
        c.getContext("2d").drawImage(img, 0, 0, c.width, c.height);
        URL.revokeObjectURL(url);
        c.toBlob(function (b) { ok(b ? new File([b], archivo.name.replace(/\.\w+$/, "") + ".jpg", { type: "image/jpeg" }) : archivo); }, "image/jpeg", 0.82);
      };
      img.onerror = function () { URL.revokeObjectURL(url); ok(archivo); };
      img.src = url;
    });
  }
  document.addEventListener("change", function (e) {
    var input = e.target;
    if (input.matches && input.matches("input[data-comprimir]") && input.files && input.files.length && window.DataTransfer) {
      var lado = parseInt(input.getAttribute("data-comprimir"), 10) || 1600;
      var maxF = parseInt(input.getAttribute("data-max-fotos"), 10) || 4;
      if (input.files.length > maxF) { errorEn(input, "Sube hasta " + maxF + " fotos."); input.value = ""; return; }
      errorEn(input, "");
      var form = input.form, boton = form && form.querySelector('button[type="submit"].btn-primary');
      if (form) form.dataset.preparando = "1"; if (boton) boton.disabled = true;
      estado(input, "Preparando fotos…");
      Promise.all(Array.prototype.map.call(input.files, function (f) { return achicar(f, lado); })).then(function (lista) {
        var dt = new DataTransfer(); lista.forEach(function (f) { dt.items.add(f); });
        input.files = dt.files;
        estado(input, "");
        if (form) delete form.dataset.preparando; if (boton) boton.disabled = false;
      });
    }
    if (input.matches && input.matches("input[data-max-mb]") && input.files && input.files[0]) {
      var max = parseInt(input.getAttribute("data-max-mb"), 10) * 1024 * 1024;
      if (input.files[0].size > max) { errorEn(input, "El video pesa más de " + input.getAttribute("data-max-mb") + " MB. Grábalo más corto."); input.value = ""; }
      else {
        errorEn(input, ""); estado(input, "Video listo: se sube al publicar.");
        var rr = input.form && input.form.querySelector("input[data-video-ruta]"); if (rr) rr.value = "";
      }
    }
  });
  function visible(el) { return !el.closest("[hidden]") && el.offsetParent !== null; }
  /* council 03-12-2026: si falta un dato, avisar ANTES de enviar (el servidor no puede devolver las fotos elegidas) */
  document.addEventListener("submit", function (e) {
    var form = e.target, fotos = form.querySelector && form.querySelector("input[name=fotos]");
    if (!fotos) return;
    if (form.dataset.preparando) { e.preventDefault(); e.stopImmediatePropagation(); return; }
    var falta = null;
    form.querySelectorAll("input[required], select[required], textarea[required]").forEach(function (c) {
      if (!falta && visible(c) && c.type !== "file" && c.type !== "radio" && !String(c.value).trim()) falta = c;
    });
    var video = form.querySelector("input[name=video]"), ruta = form.querySelector("input[data-video-ruta]");
    var sinMuestra = visible(fotos) && !(fotos.files && fotos.files.length) && !(video && video.files && video.files.length) && !(ruta && ruta.value);
    if (sinMuestra) errorEn(fotos, "Sube al menos una foto de la muestra (o un video). Sin muestra el taller no puede cotizarte.");
    if (falta || sinMuestra) {
      e.preventDefault(); e.stopImmediatePropagation();
      if (falta) { errorEn(falta, "Completa este dato."); falta.focus(); } else fotos.focus();
    }
  }, true);
  document.addEventListener("input", function (e) { if (e.target.matches && e.target.matches("[aria-invalid]") && String(e.target.value).trim()) errorEn(e.target, ""); });
  /* ejemplos para el cliente cuando elige «Busco taller» */
  function ejemplos() {
    var t = document.querySelector('input[name=tipo]:checked, input[name=tipo][type=hidden]'); if (!t) return;
    document.querySelectorAll("[data-ph-taller]").forEach(function (c) {
      if (!c.dataset.phBase) c.dataset.phBase = c.getAttribute("placeholder") || "";
      c.setAttribute("placeholder", t.value === "taller" ? c.getAttribute("data-ph-taller") : c.dataset.phBase);
    });
  }
  document.addEventListener("change", function (e) { if (e.target.name === "tipo") ejemplos(); });
  ejemplos();
  document.querySelectorAll("input[data-video-ruta]").forEach(function (r) {
    var v = r.form && r.form.querySelector("input[name=video]");
    if (r.value && v) estado(v, "Video ya subido ✓ (si eliges otro, se cambia)");
  });
  document.addEventListener("submit", function (e) {
    var form = e.target, input = form.querySelector && form.querySelector('input[data-video-directo="1"]');
    var ruta = form.querySelector && form.querySelector("input[data-video-ruta]");
    if (!input || !ruta || !input.files || !input.files[0] || ruta.value || form.dataset.subiendo) return;
    if (input.closest("[hidden]") || input.closest(".field").hidden) { input.value = ""; return; }  // no es «Busco taller»
    e.preventDefault();
    var archivo = input.files[0], boton = form.querySelector('button[type="submit"]');
    form.dataset.subiendo = "1"; if (boton) boton.disabled = true;
    errorEn(input, ""); estado(input, "Subiendo video… 0%");
    var datos = new FormData();
    datos.append("csrfmiddlewaretoken", form.querySelector("[name=csrfmiddlewaretoken]").value);
    datos.append("tipo", archivo.type || "video/mp4"); datos.append("tamano", archivo.size);
    var fallo = function (texto) { delete form.dataset.subiendo; if (boton) boton.disabled = false; estado(input, ""); errorEn(input, texto); input.focus(); };
    fetch("/avisos/video/firmar/", { method: "POST", body: datos, credentials: "same-origin" })
      .then(function (r) { return r.json(); })
      .then(function (d) {
        if (d.error) return fallo(d.error);
        if (!d.directo) { form.submit(); return; }  // local: va en el formulario
        var x = new XMLHttpRequest();
        x.open("PUT", d.subir); x.setRequestHeader("Content-Type", archivo.type || "video/mp4");
        var ultimo = -1;
        x.upload.onprogress = function (ev) {
          if (!ev.lengthComputable) return;
          var pct = Math.floor(ev.loaded * 4 / ev.total) * 25;  // el lector de pantalla oye 25 %, 50 %, 75 %
          if (pct !== ultimo) { ultimo = pct; estado(input, "Subiendo video… " + pct + "%"); }
        };
        x.onload = function () {
          if (x.status >= 200 && x.status < 300) { ruta.value = d.ruta; input.value = ""; estado(input, "Video subido ✓"); form.submit(); }
          else fallo("No se pudo subir el video. Revisa tu internet y vuelve a tocar «Publicar».");
        };
        x.onerror = function () { fallo("No se pudo subir el video. Revisa tu internet y vuelve a tocar «Publicar»."); };
        x.send(archivo);
      })
      .catch(function () { fallo("No se pudo subir el video. Revisa tu internet y vuelve a tocar «Publicar»."); });
  });
})();

/* Verificación (03-12-2026): no enviar mientras se achican las fotos ni dos veces */
(function () {
  var form = document.getElementById("vf-form");
  if (!form) return;
  form.addEventListener("submit", function (e) {
    if (form.dataset.preparando) { e.preventDefault(); return; }
    /* Vercel no recibe envíos de más de 4.5 MB: pedir que suba de a pocos */
    var total = 0, ultimo = null;
    form.querySelectorAll("input[type=file]").forEach(function (i) { if (i.files && i.files.length) { ultimo = i; Array.prototype.forEach.call(i.files, function (f) { total += f.size; }); } });
    if (total > 4 * 1024 * 1024) {
      e.preventDefault();
      if (typeof errorEn === "function") errorEn(ultimo, "Es mucho para un solo envío. Toca «Guardar y seguir después» con menos archivos y luego sube el resto.");
      else alert("Es mucho para un solo envío. Sube menos archivos y toca «Guardar»; luego sube el resto.");
      return;
    }
    var b = e.submitter; if (b) { setTimeout(function () { b.disabled = true; b.setAttribute("aria-busy", "true"); }, 0); }
  });
})();

/* Avisos al celular (Claude 03-12-2026, Percy «ok»): «Para ti» → panel de avisos. Web Push del navegador.
   council 2.ª ronda: arranca neutro («Revisando…», todo oculto) para no parpadear; píldora de estado; la pregunta
   «¿Te apareció?» va fuera de la región viva y el foco nunca se pierde. */
(function () {
  var panel = document.getElementById("avisos-whatsapp");
  if (panel && location.hash === "#avisos-whatsapp") panel.focus({ preventScroll: true });
  var caja = document.querySelector("[data-push]");
  if (!caja) return;
  function q(sel) { return caja.querySelector(sel); }
  var activar = q("[data-push-activar]"), quitar = q("[data-push-quitar]"), probar = q("[data-push-probar]");
  var revisar = q("[data-push-revisar]"), chip = q("[data-push-chip]"), msg = q(".push-msg");
  var pregunta = q(".push-pregunta"), ayuda = q(".push-ayuda");
  var csrf = (q("[name=csrfmiddlewaretoken]") || {}).value || "";
  var CHIP = { activo: "✓ Activado", apagado: "Apagado", bloqueado: "Bloqueado en el celular", iphone: "Falta un paso", no: "No disponible aquí", error: "Sin preparar" };
  function estado(nombre) {
    caja.querySelectorAll("[data-push-estado]").forEach(function (p) { p.hidden = p.getAttribute("data-push-estado") !== nombre; });
    activar.hidden = nombre !== "apagado";
    revisar.hidden = nombre !== "bloqueado";
    probar.hidden = quitar.hidden = nombre !== "activo";
    if (nombre !== "activo") pregunta.hidden = true;
    chip.textContent = CHIP[nombre] || "";
    chip.classList.toggle("ok", nombre === "activo");
    chip.classList.toggle("alerta", nombre === "bloqueado");
  }
  function clave(b64) {
    var s = (b64 + "===".slice((b64.length + 3) % 4)).replace(/-/g, "+").replace(/_/g, "/");
    var bin = atob(s), out = new Uint8Array(bin.length);
    for (var i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
    return out;
  }
  function enviar(url, cuerpo) {
    return fetch(url, { method: "POST", credentials: "same-origin",
      headers: { "Content-Type": "application/json", "X-CSRFToken": csrf }, body: JSON.stringify(cuerpo || {}) })
      .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); });
  }
  var ios = /iphone|ipad|ipod/i.test(navigator.userAgent);
  var instalada = window.matchMedia && window.matchMedia("(display-mode: standalone)").matches || navigator.standalone;
  if (!window.isSecureContext) { estado("error"); return; }
  if (!("serviceWorker" in navigator) || !("PushManager" in window) || !("Notification" in window)) {
    estado(ios && !instalada ? "iphone" : "no"); return;
  }
  if (Notification.permission === "denied") { estado("bloqueado"); }
  else navigator.serviceWorker.register("/sw.js", { scope: "/" }).then(function (reg) {
    return reg.pushManager.getSubscription();
  }).then(function (sub) {
    if (sub && caja.dataset.activo === "1") estado("activo");
    else if (sub) enviar(caja.dataset.urlActivar, sub.toJSON()).then(function () { estado("activo"); }, function () { estado("apagado"); });
    else estado("apagado");
  }).catch(function () { estado("error"); });

  revisar.addEventListener("click", function () { location.reload(); });

  function probarAviso(texto) {
    /* etiqueta nueva cada vez (con la misma, Android reemplaza el aviso en silencio), vibra y se queda hasta que lo toquen */
    msg.textContent = "";
    navigator.serviceWorker.ready.then(function (reg) {
      return reg.showNotification("ChambaTex", { body: texto, icon: "/static/icons/icon-192.png", tag: "chambatex-prueba-" + Date.now(),
        renotify: true, requireInteraction: true, vibrate: [200, 100, 200], data: { url: "/para-ti/" } });
    }).then(function () {
      pregunta.hidden = false; ayuda.hidden = true;
      q("[data-push-si]").focus();
    }).catch(function () {
      pregunta.hidden = true;
      msg.textContent = "Tu celular no dejó mostrar el aviso. Ajustes → Apps → Chrome → Notificaciones: actívalas y vuelve a probar.";
    });
  }
  probar.addEventListener("click", function () { probarAviso("Prueba: así te llegarán las novedades."); });
  q("[data-push-otra]").addEventListener("click", function () { probarAviso("Prueba: así te llegarán las novedades."); });
  q("[data-push-si]").addEventListener("click", function () {
    pregunta.hidden = true; msg.textContent = "¡Listo! Así te llegarán las novedades."; probar.focus();
    setTimeout(function () { if (msg.textContent.indexOf("¡Listo!") === 0) msg.textContent = ""; }, 6000);
  });
  q("[data-push-no]").addEventListener("click", function () { ayuda.hidden = false; ayuda.focus(); });

  activar.addEventListener("click", function () {
    activar.disabled = true; activar.setAttribute("aria-busy", "true"); msg.textContent = "";
    Notification.requestPermission().then(function (permiso) {
      if (permiso !== "granted") { throw new Error(permiso === "denied" ? "bloqueado" : "sin-permiso"); }
      return navigator.serviceWorker.ready;
    }).then(function (reg) {
      return reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: clave(caja.dataset.clave) });
    }).then(function (sub) {
      return enviar(caja.dataset.urlActivar, sub.toJSON());
    }).then(function () {
      estado("activo"); probarAviso("Listo: así te llegarán las novedades de ChambaTex.");
    }).catch(function (e) {
      if (e && e.message === "bloqueado") estado("bloqueado");
      else msg.textContent = e && e.message === "sin-permiso" ? "No diste permiso. Toca «Activar avisos en este celular» y elige «Permitir»." : "No se pudo activar. Prueba de nuevo en un momento.";
    }).finally(function () { activar.disabled = false; activar.removeAttribute("aria-busy"); });
  });

  quitar.addEventListener("click", function () {
    quitar.disabled = true; quitar.setAttribute("aria-busy", "true");
    navigator.serviceWorker.ready.then(function (reg) { return reg.pushManager.getSubscription(); }).then(function (sub) {
      var endpoint = sub ? sub.endpoint : "";
      return (sub ? sub.unsubscribe() : Promise.resolve()).then(function () { return enviar(caja.dataset.urlQuitar, { endpoint: endpoint }); });
    }).then(function () { estado("apagado"); msg.textContent = "Avisos apagados en este celular."; activar.focus(); },
      function () { msg.textContent = "No se pudo apagar. Prueba de nuevo."; })
      .finally(function () { quitar.disabled = false; quitar.removeAttribute("aria-busy"); });
  });
})();

/* Claude 07-12-2026: Mi ficha, cuántas fotos eligió en cada botón (local, máquinas, trabajos) */
document.addEventListener("change", function (e) {
  var i = e.target;
  if (!i.matches || !i.matches('input[type=file][name^="fotos_"]')) return;
  var estado = document.getElementById("fotos-estado");
  if (!estado) return;
  var partes = [];
  document.querySelectorAll('input[type=file][name^="fotos_"]').forEach(function (x) {
    if (x.files && x.files.length) partes.push(x.files.length + " de " + (document.querySelector('label[for="' + x.id + '"]').textContent.trim().replace(/^Fotos (de |del )?/, "").toLowerCase()));
  });
  estado.textContent = partes.length ? "Elegiste " + partes.join(", ") + ". Se suben al guardar." : "";
});


/* Percy 14-12-2026: ubicación (opcional) del local o la vivienda. Toma la ubicación del teléfono y la deja en los campos ocultos hasta pulsar Guardar. */
(function () {
  document.addEventListener("click", function (ev) {
    var accion = ev.target.closest && ev.target.closest("[data-gps-boton], [data-gps-quitar]");
    if (!accion) return;
    var caja = accion.closest("[data-gps]"), boton = caja.querySelector("[data-gps-boton]");
    if (boton.getAttribute("aria-disabled") === "true") return;
    var estado = caja.querySelector("[data-gps-estado]"), texto = boton.querySelector("[data-gps-texto]");
    var lat = caja.querySelector('input[name="latitud"]'), lng = caja.querySelector('input[name="longitud"]');
    var quitar = caja.querySelector("[data-gps-quitar]");
    caja.classList.remove("con-error"); estado.setAttribute("role", "status");
    if (accion === quitar) {
      lat.value = ""; lng.value = "";
      quitar.hidden = true;
      texto.textContent = "Usar mi ubicación actual";
      estado.textContent = "Se quitará tu ubicación. Toca «Guardar» al final para confirmarlo.";
      boton.focus();
      return;
    }
    if (!navigator.geolocation) { caja.classList.add("con-error"); estado.setAttribute("role", "alert"); estado.textContent = "Tu navegador no permite ubicación. Prueba desde el celular."; return; }
    boton.setAttribute("aria-disabled", "true"); estado.textContent = "Buscando tu ubicación… acepta el permiso si el celular lo pide.";
    navigator.geolocation.getCurrentPosition(function (pos) {
      lat.value = pos.coords.latitude.toFixed(6); lng.value = pos.coords.longitude.toFixed(6);
      if (quitar) quitar.hidden = false;
      boton.removeAttribute("aria-disabled"); texto.textContent = "Volver a tomar mi ubicación";
      estado.textContent = "Ubicación tomada (precisión de unos " + Math.round(pos.coords.accuracy) + " m). Toca «Guardar» al final para dejarla guardada. Tu ubicación en el mapa nunca se muestra al público.";
    }, function (err) {
      boton.removeAttribute("aria-disabled"); caja.classList.add("con-error"); estado.setAttribute("role", "alert");
      estado.textContent = err.code === 1 ? "No hay problema, es opcional. Si luego quieres activarla: toca el candado de la barra del navegador → Permisos → Ubicación → Permitir."
                                           : "No pudimos tomar tu ubicación. Sal a un lugar abierto y vuelve a intentar.";
    }, { enableHighAccuracy: true, timeout: 20000, maximumAge: 0 });
  });
})();

/* Percy 14-12-2026 (council): «Ahora no» oculta el aviso de ubicación 7 días */
(function () {
  var aviso = document.querySelector("[data-aviso-ubic]"); if (!aviso) return;
  try { var t = parseInt(localStorage.getItem("ubicAhoraNo") || "0", 10); if (t && Date.now() - t < 7 * 864e5) aviso.hidden = true; } catch (e) {}
  aviso.addEventListener("click", function (ev) {
    if (!ev.target.closest("[data-aviso-ubic-cerrar]")) return;
    aviso.hidden = true; try { localStorage.setItem("ubicAhoraNo", String(Date.now())); } catch (e) {}
  });
})();
