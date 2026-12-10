// Keeps the app's shell on the phone so it opens instantly; the API always goes to the network.
const SHELL = "jarvis-shell-v6";
const FILES = ["/", "/index.html", "/style.css", "/app.js", "/views.js", "/holo.js", "/hologram.js", "/manifest.webmanifest", "/icons/orb-192.png?v=2", "/icons/orb-180.png?v=2"];
self.addEventListener("install", (e) => { e.waitUntil(caches.open(SHELL).then((c) => c.addAll(FILES))); self.skipWaiting(); });
self.addEventListener("activate", (e) => {
  e.waitUntil(caches.keys().then((ks) => Promise.all(ks.filter((k) => k !== SHELL).map((k) => caches.delete(k)))));
  self.clients.claim();
});
self.addEventListener("fetch", (e) => {
  const url = new URL(e.request.url);
  if (e.request.method !== "GET" || url.pathname.startsWith("/api/")) return;
  e.respondWith(fetch(e.request).then((r) => {  // network first: you always get the newest app
    const copy = r.clone();
    caches.open(SHELL).then((c) => c.put(e.request, copy));
    return r;
  }).catch(() => caches.match(e.request).then((r) => r || caches.match("/index.html"))));
});
