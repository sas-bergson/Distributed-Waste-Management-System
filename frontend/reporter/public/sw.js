const CACHE_NAME = 'dwms-reporter-v1';
const ASSETS_TO_CACHE = [
  '/',
  '/manifest.webmanifest',
  '/offline.html',
  '/locales/en.json',
  '/locales/fr.json'
];

// Installation : mise en cache des fichiers statiques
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

  // RÈGLE D'OR DE TON OPENAPI : 
  // Ne JAMAIS mettre en cache les requêtes API (POST, PATCH, et /reports)
  if (
    event.request.method !== 'GET' || 
    url.pathname.includes('/reports') || 
    url.pathname.startsWith('/v1/api/')
  ) {
    // On laisse passer la requête normalement vers le réseau (le Gateway)
    return; 
  }

  // Stratégie : Network First pour les traductions (pour avoir les mises à jour)
  // Fallback sur le cache si on est hors ligne
  event.respondWith(
    fetch(event.request)
      .then((response) => {
        // Si la réponse est bonne, on met à jour le cache
        const responseClone = response.clone();
        caches.open(CACHE_NAME).then((cache) => {
          cache.put(event.request, responseClone);
        });
        return response;
      })
      .catch(() => {
        // Si le réseau échoue, on sert depuis le cache
        return caches.match(event.request).then((cachedResponse) => {
          if (cachedResponse) {
            return cachedResponse;
          }
          // Si la page n'est pas dans le cache et qu'on est hors ligne, on affiche offline.html
          if (event.request.mode === 'navigate') {
            return caches.match('/offline.html');
          }
        });
      })
  );
});
