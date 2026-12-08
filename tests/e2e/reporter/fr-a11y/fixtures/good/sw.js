// Fixture service worker: pre-caches the app shell, serves /offline.html for
// uncached pages, and never caches the report API.
const CACHE = "fixture-good-v1";
const SHELL = ["/report", "/offline.html", "/manifest.webmanifest", "/locales/en.json", "/locales/fr.json"];

self.addEventListener("install", (event) => {
  event.waitUntil(caches.open(CACHE).then((cache) => cache.addAll(SHELL)));
  self.skipWaiting();
});
self.addEventListener("activate", (event) => event.waitUntil(self.clients.claim()));
self.addEventListener("fetch", (event) => {
  const { pathname } = new URL(event.request.url);
  if (event.request.method !== "GET" || pathname.startsWith("/v1/api/")) return;
  event.respondWith(
    fetch(event.request)
      .then((response) => {
        const copy = response.clone();
        caches.open(CACHE).then((cache) => cache.put(event.request, copy));
        return response;
      })
      .catch(async () => (await caches.match(event.request)) ?? (event.request.mode === "navigate" ? caches.match("/offline.html") : Response.error())),
  );
});
