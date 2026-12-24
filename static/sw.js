const CACHE_NAME = "v2p-pages-v2";
const CORE = [
  "/",
  "/login",
  "/dashboard",
  "/admin",
  "/voice-to-procedure",
  "/translator",
  "/static/nav.js",
  "/static/manifest.json"
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(CORE).catch(() => {}))
  );
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((names) =>
      Promise.all(names.map((n) => n !== CACHE_NAME && caches.delete(n)))
    )
  );
  self.clients.claim();
});

self.addEventListener("fetch", (event) => {
  const req = event.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);
  if (url.origin !== location.origin) return;

  if (
    url.pathname.startsWith("/transcribe") ||
    url.pathname.startsWith("/translate-ajax") ||
    url.pathname.startsWith("/recording/") ||
    url.pathname.startsWith("/admin/recording/") ||
    url.pathname.startsWith("/upload-recording")
  ) {
    return;
  }

  if (url.pathname.startsWith("/static/")) {
    event.respondWith(
      caches.match(req).then((cached) => cached || fetch(req))
    );
    return;
  }

  event.respondWith(
    caches.open(CACHE_NAME).then(async (cache) => {
      const cached = await cache.match(req);
      const network = fetch(req).then((res) => {
        if (res && res.status === 200) cache.put(req, res.clone());
        return res;
      }).catch(() => null);
      return cached || (await network) || new Response("Offline", { status: 503 });
    })
  );
});