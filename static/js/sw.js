// Service worker minimal — sert uniquement à rendre SIGFOR installable comme
// application de bureau (PWA). Pas de cache offline volontaire : les données
// de forages doivent toujours venir du serveur, jamais d'une copie locale
// périmée.
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (event) => event.waitUntil(self.clients.claim()));
self.addEventListener("fetch", () => {
  // Aucune interception : toutes les requêtes passent directement au réseau.
});
