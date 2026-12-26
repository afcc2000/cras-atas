"use strict";

const CACHE_NAME = "cras-atas-shell-v18";
const APP_SHELL = [
  "/",
  "/index.html",
  "/manifest.webmanifest",
  "/css/tokens.css",
  "/css/app.css",
  "/css/glass.css",
  "/css/print.css",
  "/js/app.js",
  "/js/api.js",
  "/js/recorder.js",
  "/js/views.js",
  "/js/export.js",
  "/js/player.js",
  "/js/preferences.js",
  "/js/viewport.js",
  "/js/ai-settings.js",
  "/js/ai-text.js",
  "/icons/favicon.svg",
  "/icons/icon-192.png",
  "/icons/icon-512.png",
  "/fonts/CinzelDecorative-Regular.ttf",
  "/fonts/CormorantGaramond-MediumItalic-latin.woff2",
  "/fonts/RobotoFlex-wght300-700-latin.woff2"
];
const SHELL_PATHS = new Set(APP_SHELL);
// Ids de reunião são UUID v4 em minúsculas (como o backend gera). Nada fora disso vira URL.
const MEETING_ID_PATTERN = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/;
// Prazo para a página confirmar o "open-meeting": limita só a espera do service worker. A
// mensagem continua na fila da página, que a trata quando voltar a rodar.
const OPEN_MEETING_ACK_MS = 3000;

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

// Pede à página aberta que mostre a reunião trocando só o hash. Resolve `true` quando a
// página confirma pelo MessageChannel; `false` sem resposta no prazo (aba ainda carregando
// ou JS parado: a mensagem segue na fila e é tratada ao destravar) ou se não pôde ser enviada.
function askPageToOpen(client, id) {
  return new Promise((resolve) => {
    const channel = new MessageChannel();
    const timer = setTimeout(() => {
      channel.port1.close();
      resolve(false);
    }, OPEN_MEETING_ACK_MS);
    channel.port1.onmessage = (message) => {
      clearTimeout(timer);
      channel.port1.close();
      resolve(Boolean(message.data && message.data.type === "open-meeting-ack"));
    };
    try {
      client.postMessage({ type: "open-meeting", id }, [channel.port2]);
    } catch {
      clearTimeout(timer);
      resolve(false);
    }
  });
}

// Aviso de conclusão (RF-07, #31): o toque abre a reunião numa janela do app já aberta ou
// numa nova. Sem push de servidor: a notificação vem de showNotification na própria página.
self.addEventListener("notificationclick", (event) => {
  event.notification.close();
  const data = event.notification.data || {};
  const id = typeof data.id === "string" && MEETING_ID_PATTERN.test(data.id) ? data.id : null;
  const target = new URL(id ? `/#/reuniao/${id}` : "/#/historico", self.location.origin).href;
  event.waitUntil((async () => {
    const windows = await self.clients.matchAll({ type: "window" });
    const client = windows.find((item) => new URL(item.url).origin === self.location.origin);
    if (client) {
      let focused = client;
      try {
        focused = (await client.focus()) || client;
      } catch {
        // Sem permissão de foco: a mensagem segue para a mesma janela.
      }
      // Nunca navigate(): ele recarrega a aba e perde a ata em edição, a gravação e o envio
      // pendente, mesmo quando a página só demorou a responder. A página troca só o hash; sem
      // confirmação no prazo, a janela fica focada e a mensagem é tratada quando a página
      // destravar (review do PR #96, verificado no navegador na F3).
      await askPageToOpen(focused, id);
      return;
    }
    await self.clients.openWindow(target);
  })());
});
