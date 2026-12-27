// Build prepends a complete byte manifest. Keep the prior version until all clients exit.
const prefix = 'mtglab-v1-' + self.registration.scope + '|';
const key = prefix + VERSION;
const path = p => new URL(p, self.registration.scope).href;
self.addEventListener('install', event => event.waitUntil((async () => {
  const cache = await caches.open(key);
  try {
    for (const [name, expected] of Object.entries(ASSETS)) {
      const response = await fetch(path(name), {cache:'no-store', redirect:'error', credentials:'omit'});
      if (!response.ok) throw Error('Incomplete install');
      const hash = await crypto.subtle.digest('SHA-256', await response.clone().arrayBuffer());
      const hex = Array.from(new Uint8Array(hash), b=>b.toString(16).padStart(2,'0')).join('');
      if (hex !== expected) throw Error('Version mismatch');
      await cache.put(path(name), response);
    }
  } catch (error) {
    await caches.delete(key);
    throw error;
  }
})()));
self.addEventListener('activate', event => event.waitUntil((async () => {
  for (const id of await caches.keys())
    if (id.startsWith(prefix) && id !== key) await caches.delete(id);
  await self.clients.claim();
})()));
self.addEventListener('fetch', event => {
  const url = event.request.url === path('./') ? path('index.html') : event.request.url;
  event.respondWith((async () => {
    if (event.request.method !== 'GET' || !Object.keys(ASSETS).some(name=>path(name)===url))
      return Response.error();
    return (await (await caches.open(key)).match(url)) || Response.error();
  })());
});

self.addEventListener('message', event => {
  if(event.data!=='check' || !event.ports.length)return;
  event.waitUntil((async()=>{
    const cache = await caches.open(key);
    const present = new Set((await cache.keys()).map(request=>request.url));
    event.ports[0].postMessage(Object.keys(ASSETS).every(name=>present.has(path(name))));
  })());
});
