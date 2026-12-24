// أفق OFOQ: يحفظ هيكل التطبيق ومكتبة Firebase لفتحه دون إنترنت
const CACHE = "ofoq-shell-v5";
const SDK = "https://www.gstatic.com/firebasejs/13.5.1/";
const STYLES = [
  "https://cdn.jsdelivr.net/npm/@fontsource/cairo@5.3.1/400.css",
  "https://cdn.jsdelivr.net/npm/@fontsource/cairo@5.3.1/600.css",
  "https://cdn.jsdelivr.net/npm/@fontsource/cairo@5.3.1/700.css",
  "https://cdn.jsdelivr.net/npm/@tabler/icons-webfont@3.61.0/dist/tabler-icons.min.css",
];
const SHELL = ["./", "./index.html"];
const LIBS = ["firebase-app.js", "firebase-auth.js", "firebase-firestore.js"].map(f => SDK + f);

self.addEventListener("install", event => {
  event.waitUntil((async () => {
    const cache = await caches.open(CACHE);
    await Promise.allSettled([...SHELL, ...LIBS, ...STYLES].map(url => cache.add(url)));
    await self.skipWaiting();
  })());
});

self.addEventListener("activate", event => {
  event.waitUntil((async () => {
    for (const key of await caches.keys()) {
      if (key.startsWith("ofoq-") && key !== CACHE) await caches.delete(key);
    }
    await self.clients.claim();
  })());
});

async function save(request, response) {
  if (response.ok) {
    const cache = await caches.open(CACHE);
    await cache.put(request, response.clone());
  }
  return response;
}

self.addEventListener("fetch", event => {
  const request = event.request;
  if (request.method !== "GET") return;
  const url = new URL(request.url);

  // Firebase والخط والأيقونات بإصدارات ثابتة: من الذاكرة أولاً
  if (request.url.startsWith(SDK) || url.hostname === "cdn.jsdelivr.net") {
    event.respondWith(caches.match(request).then(hit => hit || fetch(request).then(r => save(request, r))));
    return;
  }

  // صفحة التطبيق: من الشبكة أولاً لتصل التحديثات، ثم من الذاكرة
  if (request.mode === "navigate" && url.origin === self.location.origin) {
    event.respondWith(
      fetch(request).then(r => save(request, r))
        .catch(async () => (await caches.match(request, {ignoreSearch: true})) || (await caches.match("./index.html")))
    );
  }
});
