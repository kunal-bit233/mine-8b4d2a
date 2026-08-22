// Bump CACHE on every release.
const CACHE = 'fitplan-v4';
const SHELL = ['./','./index.html','./manifest.webmanifest',
               './plan.json','./foods.json',
               './assets/icons.woff2','./assets/icon-180.png',
               './assets/icon-192.png','./assets/icon-512.png'];

self.addEventListener('install', e => {
  e.waitUntil(
    caches.open(CACHE)
      .then(c => c.addAll(SHELL))
      .then(() => self.skipWaiting())          // don't wait for old tabs to close
  );
});

self.addEventListener('activate', e => {
  e.waitUntil(
    caches.keys()
      .then(ks => Promise.all(ks.filter(k => k !== CACHE).map(k => caches.delete(k))))
      .then(() => self.clients.claim())        // take over open pages immediately
  );
});

// Network-first for EVERYTHING, cache only as the offline fallback.
//
// The previous version served the shell cache-first, which meant a phone could
// hold a stale index.html indefinitely while still pulling fresh plan.json —
// new data, old UI. For a ~25 KB app, cache-first buys nothing but that bug.
// Offline still works: the catch() falls back to whatever was cached last.
self.addEventListener('fetch', e => {
  const req = e.request;
  if (req.method !== 'GET') return;
  if (!req.url.startsWith(self.location.origin)) return;

  e.respondWith(
    fetch(req)
      .then(res => {
        if (res && res.ok) {
          const copy = res.clone();
          caches.open(CACHE).then(c => c.put(req, copy));
        }
        return res;
      })
      .catch(() => caches.match(req).then(hit => hit || caches.match('./index.html')))
  );
});

// Let the page ask us to step aside for a new version.
self.addEventListener('message', e => {
  if (e.data === 'skipWaiting') self.skipWaiting();
});
