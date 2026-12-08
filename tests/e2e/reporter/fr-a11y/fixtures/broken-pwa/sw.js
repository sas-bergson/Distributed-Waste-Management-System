// BROKEN on purpose: same as fixtures/good/sw.js, but it also caches
// report API calls (see README, "Test data").
const CACHE = "fixture-broken-pwa-v1";
const SHELL = ["/report", "/offline.html", "/manifest.webmanifest", "/locales/en.json", "/locales/fr.json"];

self.addEventListener("install", (event) => {
  event.waitUntil(caches.open(CACHE).then((cache) => cache.addAll(SHELL)));
  self.skipWaiting();
});
self.addEventListener("activate", (event) => event.waitUntil(self.clients.claim()));
self.addEventListener("fetch", (event) => {
  if (event.request.method !== "GET") return; // bug: report API calls are cached too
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
