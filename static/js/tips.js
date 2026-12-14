/* Tips de costura en video: reproduce uno a la vez (tap = sonido). */
(function () {
  var strip = document.querySelector("[data-tips-strip]");
  if (!strip) return;
  var cards = Array.prototype.slice.call(strip.querySelectorAll("[data-tip-card]"));
  function pauseAll(except) {
    cards.forEach(function (card) {
      if (card === except) return;
      var v = card.querySelector("video");
      var btn = card.querySelector("[data-tip-play]");
      if (v) { v.pause(); v.removeAttribute("src"); v.load(); v.dataset.loaded = ""; }
      card.classList.remove("is-playing");
      if (btn) { btn.setAttribute("aria-pressed", "false"); btn.setAttribute("aria-label", "Reproducir: " + (btn.getAttribute("aria-label") || "").replace(/^Pausar:\s*/,"")); }
      var t = card.querySelector(".tip-card-badge-txt"); if (t) t.textContent = "Ver tip";
      var ic = card.querySelector(".tip-card-badge i"); if (ic) ic.className = "ph ph-play-fill";
    });
  }
  cards.forEach(function (card) {
    var btn = card.querySelector("[data-tip-play]");
    var video = card.querySelector("video");
    if (!btn || !video) return;
    btn.addEventListener("click", function () {
      var playing = card.classList.contains("is-playing") && !video.paused;
      if (playing) {
        video.pause();
        card.classList.remove("is-playing");
        btn.setAttribute("aria-pressed", "false");
        var t = card.querySelector(".tip-card-badge-txt"); if (t) t.textContent = "Ver tip";
        var ic = card.querySelector(".tip-card-badge i"); if (ic) ic.className = "ph ph-play-fill";
        btn.setAttribute("aria-label", btn.getAttribute("aria-label").replace(/^Pausar:\s*/, "Reproducir: "));
        return;
      }
      pauseAll(card);
      if (!video.dataset.loaded) { video.src = video.dataset.src; video.dataset.loaded = "1"; }
      var p = video.play();
      if (p && p.then) { p.catch(function () { /* autoplay bloqueado: queda poster */ }); }
      card.classList.add("is-playing");
      btn.setAttribute("aria-pressed", "true");
      var t2 = card.querySelector(".tip-card-badge-txt"); if (t2) t2.textContent = "Pausar";
      var ic2 = card.querySelector(".tip-card-badge i"); if (ic2) ic2.className = "ph ph-pause-fill";
      btn.setAttribute("aria-label", btn.getAttribute("aria-label").replace(/^Reproducir:\s*/, "Pausar: "));
    });
    video.addEventListener("ended", function () {
      card.classList.remove("is-playing");
      btn.setAttribute("aria-pressed", "false");
      var t = card.querySelector(".tip-card-badge-txt"); if (t) t.textContent = "Ver tip";
      var ic = card.querySelector(".tip-card-badge i"); if (ic) ic.className = "ph ph-play-fill";
    });
  });
})();
