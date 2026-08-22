// bump CACHE when the shell (index.html / sw.js / icons) changes
const CACHE = 'fitplan-v3';
const SHELL = ['./','./index.html','./manifest.webmanifest',
               './plan.json','./foods.json',
               './assets/icons.woff2','./assets/icon-180.png',
               './assets/icon-192.png','./assets/icon-512.png'];

self.addEventListener('install', e => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(SHELL)).then(() => self.skipWaiting()));
});

self.addEventListener('activate', e => {
  e.waitUntil(
    caches.keys()
      .then(ks => Promise.all(ks.filter(k => k !== CACHE).map(k => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', e => {
  const req = e.request;
  if (req.method !== 'GET') return;

  // content.json: ALWAYS try the network first so her phone gets his updates.
  if (new URL(req.url).pathname.match(/(plan|foods)\.json$/)) {
    e.respondWith(
      fetch(req).then(r => {
        caches.open(CACHE).then(c => c.put(req, r.clone()));
        return r;
      }).catch(() => caches.match(req))
    );
    return;
  }

  // shell: serve fast from cache, refresh in the background
  e.respondWith(
    caches.match(req).then(hit => {
      const net = fetch(req).then(r => {
        caches.open(CACHE).then(c => c.put(req, r.clone()));
        return r;
      }).catch(() => hit);
      return hit || net;
    })
  );
});
