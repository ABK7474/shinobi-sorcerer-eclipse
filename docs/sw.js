const CACHE = 'shinobi-live-ar-v4';
const PRECACHE = [
  './',
  './index.html',
  './live.css',
  './manifest.webmanifest',
  './js/features.js',
  './js/mlp.js',
  './js/audio.js',
  './js/live_ar.js',
  './model/seal_mlp_meta.json',
  './model/seal_mlp.bin',
];

self.addEventListener('install', (e) => {
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll(PRECACHE)).catch(() => {}));
  self.skipWaiting();
});

self.addEventListener('activate', (e) => {
  e.waitUntil(self.clients.claim());
});

self.addEventListener('fetch', (e) => {
  if (e.request.method !== 'GET') return;
  e.respondWith(
    fetch(e.request)
      .then((res) => {
        if (res.ok && e.request.url.startsWith(self.location.origin)) {
          const clone = res.clone();
          caches.open(CACHE).then((c) => c.put(e.request, clone)).catch(() => {});
        }
        return res;
      })
      .catch(() => caches.match(e.request))
  );
});
