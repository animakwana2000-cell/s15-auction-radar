/* RAKU app worker: keeps the page shell on the device so the app opens instantly,
   and always asks the network first for listings so prices stay current. */
const SHELL = 'raku-shell-v8';
const FILES = ['./', 'index.html', 'radar.html', 'catalog.html', 'part.html', 'credits.html', 'frame.css?v=7', 'frame.js?v=3', 'auth.js?v=3', 'garage.js?v=2', 'ship.js?v=2', 'auth-config.js?v=2',
  'app.js?v=1', 'manifest.webmanifest', 'icons/icon-192.png', 'icons/icon-512.png', 'icons/apple-touch-icon.png'];

self.addEventListener('install', e => {
  e.waitUntil(caches.open(SHELL).then(c => c.addAll(FILES)).then(() => self.skipWaiting()));
});
self.addEventListener('activate', e => {
  e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== SHELL).map(k => caches.delete(k))))
    .then(() => self.clients.claim()));
});
self.addEventListener('fetch', e => {
  const url = new URL(e.request.url);
  if (e.request.method !== 'GET' || url.origin !== location.origin) return;  // Firebase, Google, Yahoo photos: straight to network
  const isData = url.pathname.endsWith('.json');
  if (isData || e.request.mode === 'navigate') {
    // Network first: fresh listings and pages; fall back to the saved copy when offline.
    e.respondWith(fetch(e.request).then(r => {
      if (r.ok && !isData) caches.open(SHELL).then(c => c.put(e.request, r.clone()));
      return r;
    }).catch(() => caches.match(e.request, {ignoreSearch: !isData}).then(m => m || caches.match('index.html'))));
    return;
  }
  e.respondWith(caches.match(e.request).then(m => m || fetch(e.request)));
});
