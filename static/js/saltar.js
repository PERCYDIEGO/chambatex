/* Percy 09-12-2026 («falta el botón para moverme dentro de cada prenda… y en todas donde veas conveniente»).
   <nav class="saltar" data-saltar> con enlaces a #partes de la página: marca la parte que estás viendo y, al bajar,
   muestra un botón «Arriba». Sin JS los enlaces igual funcionan. */
(function () {
  var nav = document.querySelector("nav[data-saltar]");
  if (!nav) return;
  if (nav.hasAttribute("data-auto")) {   // arma los botones con los títulos de las partes que tenga la página
    var vistos = 0;
    document.querySelectorAll("main section").forEach(function (s) {
      var h = s.querySelector("h2");
      if (!h || s.closest(".side-card, .llegada, aside, dialog") || s.parentElement.closest("section")) return;
      if (!s.id) s.id = "parte-" + (++vistos);
      var a = document.createElement("a");
      a.href = "#" + s.id;
      a.textContent = (h.textContent || "").replace(/\s+/g, " ").replace(/\d+$/, "").trim().slice(0, 28);
      nav.appendChild(a);
    });
    if (nav.children.length < 3) { nav.remove(); return; }
  }
  var enlaces = Array.prototype.slice.call(nav.querySelectorAll('a[href^="#"]'));  // «Siguiente prenda» (otra página) no se marca
  var partes = enlaces.map(function (a) { return document.getElementById(a.getAttribute("href").slice(1)); });
  function marcar(i) {
    enlaces.forEach(function (a, j) { if (j === i) a.setAttribute("aria-current", "true"); else a.removeAttribute("aria-current"); });
    var a = enlaces[i];
    if (a && nav.scrollWidth > nav.clientWidth) nav.scrollTo({ left: a.offsetLeft - (nav.clientWidth - a.offsetWidth) / 2, behavior: "smooth" });
  }
  var actual = -1, fijo = -1;
  function revisar() {
    var i = -1, linea = nav.getBoundingClientRect().bottom + window.innerHeight * 0.25;
    partes.forEach(function (p, j) { if (p && p.getBoundingClientRect().top <= linea) i = j; });
    if (window.innerHeight + window.scrollY >= document.documentElement.scrollHeight - 4) i = partes.length - 1;  // al fondo: la última
    if (fijo >= 0) i = fijo;
    if (i !== actual) { actual = i; marcar(i); }
    arriba.hidden = window.scrollY < window.innerHeight * 1.2;
  }
  enlaces.forEach(function (a, j) {   // al tocar, se marca ya (no espera a que termine de bajar)
    a.addEventListener("click", function () { fijo = j; actual = j; marcar(j); setTimeout(function () { fijo = -1; }, 900); });
  });
  var arriba = document.createElement("button");
  arriba.type = "button"; arriba.className = "btn-arriba"; arriba.hidden = true; arriba.setAttribute("aria-label", "Volver arriba");
  arriba.innerHTML = '<i class="ph ph-caret-down" aria-hidden="true"></i><span aria-hidden="true">Arriba</span>';
  arriba.addEventListener("click", function () {
    var quieto = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    window.scrollTo({ top: 0, behavior: quieto ? "auto" : "smooth" });
    var h1 = document.querySelector("main h1"); if (h1) { h1.setAttribute("tabindex", "-1"); h1.focus({ preventScroll: true }); }
  });
  document.body.appendChild(arriba);
  var pendiente = false;
  window.addEventListener("scroll", function () {
    if (pendiente) return; pendiente = true;
    requestAnimationFrame(function () { pendiente = false; revisar(); });
  }, { passive: true });
  revisar();
})();
