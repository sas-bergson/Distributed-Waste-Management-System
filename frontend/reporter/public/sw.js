const CACHE_NAME = 'dwms-reporter-v2';
const ASSETS_TO_CACHE = [
  '/',
  '/manifest.webmanifest',
  '/locales/en.json',
  '/locales/fr.json'
  // Pas de offline.html ici : le secours hors ligne est généré en text/plain dans fetch
];

// Installation : pré-mise en cache du shell et des packs de traduction
self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => {
      return cache.addAll(ASSETS_TO_CACHE);
    })
  );
  self.skipWaiting();
});

// Activation : nettoyage des anciens caches
self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((cacheNames) => {
      return Promise.all(
        cacheNames.map((cache) => {
          if (cache !== CACHE_NAME) {
            return caches.delete(cache);
          }
        })
      );
    })
  );
  self.clients.claim();
});

// Interception des requêtes (Fetch)
self.addEventListener('fetch', (event) => {
  const url = new URL(event.request.url);

  // RÈGLE D'OR : Ne JAMAIS intercepter / mettre en cache les requêtes non-GET ou API
  if (
    event.request.method !== 'GET' ||
    url.pathname.includes('/reports') ||
    url.pathname.startsWith('/v1/api/')
  ) {
    return;
  }

  // Stratégie : Network First (mise en cache uniquement si réponse valide et même origine)
  event.respondWith(
    fetch(event.request)
      .then((response) => {
        if (response && response.ok && url.origin === self.location.origin) {
          const responseClone = response.clone();
          caches.open(CACHE_NAME).then((cache) => {
            cache.put(event.request, responseClone);
          });
        }
        return response;
      })
      .catch(() => {
        // Si le réseau échoue, on sert depuis le cache
        return caches.match(event.request).then((cachedResponse) => {
          if (cachedResponse) {
            return cachedResponse;
          }

          // FALLBACK SANS FICHIER HTML
          // On génère la réponse directement en JavaScript (non mise en cache)
          if (event.request.mode === 'navigate') {
            return new Response(
              'You are offline. / Vous êtes hors ligne.',
              {
                status: 503,
                headers: {
                  'Content-Type': 'text/plain; charset=utf-8',
                  'Cache-Control': 'no-cache, no-store, must-revalidate',
                },
              }
            );
          }

          return new Response('Offline', {
            status: 503,
            headers: { 'Content-Type': 'text/plain; charset=utf-8' },
          });
        });
      })
  );
});
