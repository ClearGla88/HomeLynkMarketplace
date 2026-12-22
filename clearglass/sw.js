/* ClearGlass Command service worker (optional).
   Put this file next to index.html and serve the folder over HTTPS or
   http://localhost. Browsers never run service workers from file://.
   - The app page: network first, cached copy when offline.
   - Leaflet 1.9.4 from cdn.jsdelivr.net: stale-while-revalidate.
   - CARTO basemap tiles: stale-while-revalidate, at most 300 tiles. Tiles are
     cached only when the tile server allows CORS; otherwise they pass through.
   Nothing else is cached, and no request is changed or sent anywhere new. */
const VERSION = 'cg8-1';
const SHELL = `${VERSION}-shell`;
const CDN = `${VERSION}-cdn`;
const TILES = `${VERSION}-tiles`;
const TILE_MAX = 300;
const KEEP = [SHELL, CDN, TILES];

self.addEventListener('install', event => {
  event.waitUntil((async () => {
    const cache = await caches.open(SHELL);
    await Promise.allSettled(['./', './index.html'].map(async path => {
      const res = await fetch(path, { cache: 'no-cache' });
      if (res.ok && res.type === 'basic') await cache.put(path, res);
    }));
    await self.skipWaiting();
  })());
});

self.addEventListener('activate', event => {
  event.waitUntil((async () => {
    const names = await caches.keys();
    await Promise.all(names.filter(n => n.startsWith('cg8-') && !KEEP.includes(n)).map(n => caches.delete(n)));
    await self.clients.claim();
  })());
});

async function trim(name, max) {
  const cache = await caches.open(name);
  const keys = await cache.keys();
  for (let i = 0; i < keys.length - max; i++) await cache.delete(keys[i]);
}

async function pageNetworkFirst(event) {
  const req = event.request;
  const cache = await caches.open(SHELL);
  try {
    const res = await fetch(req);
    if (res.ok && res.type === 'basic') event.waitUntil(cache.put(req, res.clone()));
    return res;
  } catch (err) {
    const hit = (await cache.match(req, { ignoreSearch: true })) || (await cache.match('./index.html')) || (await cache.match('./'));
    if (hit) return hit;
    throw err;
  }
}

async function corsCopy(req) {
  if (req.mode !== 'no-cors') return fetch(req);
  try { return await fetch(req.url, { mode: 'cors', credentials: 'omit', referrerPolicy: 'no-referrer' }); }
  catch { return fetch(req); }
}

async function staleWhileRevalidate(event, name, max) {
  const req = event.request;
  const cache = await caches.open(name);
  const hit = await cache.match(req.url);
  const update = corsCopy(req).then(async res => {
    if (res.ok && res.type !== 'opaque') {
      await cache.put(req.url, res.clone());
      if (max) await trim(name, max);
    }
    return res;
  });
  if (hit) {
    event.waitUntil(update.catch(() => undefined));
    return hit;
  }
  return update;
}

self.addEventListener('fetch', event => {
  const req = event.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  if (req.mode === 'navigate' && url.origin === self.location.origin) { event.respondWith(pageNetworkFirst(event)); return; }
  if (url.hostname === 'cdn.jsdelivr.net' && url.pathname.startsWith('/npm/leaflet@1.9.4/')) { event.respondWith(staleWhileRevalidate(event, CDN, 0)); return; }
  if (url.hostname.endsWith('.basemaps.cartocdn.com')) event.respondWith(staleWhileRevalidate(event, TILES, TILE_MAX));
});
