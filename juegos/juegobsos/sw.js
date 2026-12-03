/* Service Worker del juego de BSOs: Web Push + notificaciones. */
self.addEventListener("install", (event) => {
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(self.clients.claim());
});

self.addEventListener("push", (event) => {
  let data = {};
  try { data = event.data ? event.data.json() : {}; } catch (e) { data = { body: event.data ? event.data.text() : "" }; }
  const title = data.title || "Peskito y Medio · Juego de BSOs";
  const options = {
    body: data.body || "Tienes novedades en el ranking.",
    icon: data.icon || "../../icons/bso-192.png",
    badge: data.badge || "../../icons/bso-badge-96.png",
    tag: data.tag || "pym-bso",
    renotify: !!data.renotify,
    data: { url: data.url || "./ranking.html" }
  };
  event.waitUntil(self.registration.showNotification(title, options));
});

self.addEventListener("notificationclick", (event) => {
  event.notification.close();
  const rawUrl = (event.notification.data && event.notification.data.url) || "./ranking.html";
  const targetUrl = new URL(rawUrl, self.registration.scope).href;
  event.waitUntil((async () => {
    const all = await clients.matchAll({ type: "window", includeUncontrolled: true });
    // 1) Ya hay una ventana en la URL destino: solo enfocarla.
    for (const client of all) {
      if (client.url === targetUrl && "focus" in client) return client.focus();
    }
    // 2) Hay ventana del juego pero en otra página: navegarla si el navegador lo permite.
    for (const client of all) {
      if (!("focus" in client)) continue;
      if ("navigate" in client) {
        try {
          await client.navigate(targetUrl);
          return client.focus();
        } catch (e) {}
      }
    }
    // 3) Fallback: abrir ventana nueva. Cubre navegadores sin client.navigate()
    // y casos donde enfocar una ventana existente no lleva al ranking.
    if (clients.openWindow) return clients.openWindow(targetUrl);
    if (all.length && "focus" in all[0]) return all[0].focus();
  })());
});