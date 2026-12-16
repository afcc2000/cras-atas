"use strict";

const CACHE_NAME = "cras-atas-shell-v2";
const APP_SHELL = [
  "/",
  "/index.html",
  "/manifest.webmanifest",
  "/css/tokens.css",
  "/css/app.css",
  "/css/print.css",
  "/js/app.js",
  "/js/api.js",
  "/js/recorder.js",
  "/js/views.js",
  "/js/export.js",
  "/icons/favicon.svg",
  "/icons/icon-192.png",
  "/icons/icon-512.png"
];
const SHELL_PATHS = new Set(APP_SHELL);

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then(async (cache) => {
      // Some app-shell files arrive in later implementation slices. Cache only
      // successful static responses so the PWA remains installable meanwhile.
      await Promise.all(APP_SHELL.map(async (path) => {
        try {
          const response = await fetch(path, { cache: "no-store" });
          if (response.ok && response.type === "basic") {
            await cache.put(path, response);
          }
        } catch {
          // An unavailable shell asset is fetched normally when first requested.
        }
      }));
      return self.skipWaiting();
    })
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(
        keys
          .filter((key) => key.startsWith("cras-atas-shell-") && key !== CACHE_NAME)
          .map((key) => caches.delete(key))
      ))
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (event) => {
  const request = event.request;
  const url = new URL(request.url);

  // API data, uploads and all non-GET requests are always network-only.
  if (request.method !== "GET" || url.origin !== self.location.origin || url.pathname.startsWith("/api/")) {
    return;
  }

  // Never turn this into a general runtime cache: only the explicit shell list
  // may be read from or written to Cache Storage.
  if (!SHELL_PATHS.has(url.pathname)) {
    return;
  }

  event.respondWith(
    caches.open(CACHE_NAME).then(async (cache) => {
      const cached = await cache.match(url.pathname);
      if (cached) {
        return cached;
      }

      const response = await fetch(request);
      if (response.ok && response.type === "basic") {
        await cache.put(url.pathname, response.clone());
      }
      return response;
    })
  );
});
