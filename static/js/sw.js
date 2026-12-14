/* ChambaTex: avisos al celular (Percy 03-12-2026). Solo muestra el aviso y abre la página al tocarlo.
   No guarda páginas en caché: la web siempre se ve al día. */
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (e) => e.waitUntil(self.clients.claim()));

self.addEventListener("push", (e) => {
  let d = {};
  try { d = e.data ? e.data.json() : {}; } catch (_) { d = { body: e.data ? e.data.text() : "" }; }
  const url = typeof d.url === "string" && d.url.startsWith("/") && !d.url.startsWith("//") ? d.url : "/para-ti/";
  e.waitUntil(self.registration.showNotification(d.title || "ChambaTex", {
    body: d.body || "Tienes novedades para ti.",
    icon: "/static/icons/icon-192.png",
    badge: "/static/icons/badge-96.png",
    tag: "chambatex-novedades",   // un aviso nuevo reemplaza al anterior: nunca se apilan
    renotify: true, vibrate: [200, 100, 200],
    data: { url },
  }));
});

self.addEventListener("notificationclick", (e) => {
  e.notification.close();
  const url = (e.notification.data && e.notification.data.url) || "/para-ti/";
  // navigate() falla en pestañas que este service worker no controla: entonces se abre una nueva (council QA)
  e.waitUntil(self.clients.matchAll({ type: "window" }).then((ventanas) => {
    const v = ventanas.find((w) => new URL(w.url).origin === self.location.origin && "focus" in w);
    if (!v) return self.clients.openWindow(url);
    return v.focus().then((w) => w.navigate(url)).catch(() => self.clients.openWindow(url));
  }));
});
