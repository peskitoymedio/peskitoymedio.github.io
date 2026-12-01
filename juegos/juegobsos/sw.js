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
  const url = (event.notification.data && event.notification.data.url) || "./ranking.html";
  event.waitUntil((async () => {
    const all = await clients.matchAll({ type: "window", includeUncontrolled: true });
    for (const client of all) {
      if ("focus" in client) {
        try {
          if ("navigate" in client) await client.navigate(new URL(url, self.registration.scope).href);
        } catch (e) {}
        return client.focus();
      }
    }
    if (clients.openWindow) return clients.openWindow(new URL(url, self.registration.scope).href);
  })());
});