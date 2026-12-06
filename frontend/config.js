// BOOKRENT Front-End Runtime Configuration
// Atur PRODUCTION_API_BASE_URL ketika backend REST API sudah memiliki alamat publik (HTTPS/HTTP).
// Contoh: "https://api-bookrent.example.com/api" atau "http://203.0.113.10:5000/api"
// Jangan gunakan localhost untuk PRODUCTION_API_BASE_URL dan jangan menaruh secret/kredensial di file ini.
(function configureBookrent() {
  var hostname = window.location && window.location.hostname ? window.location.hostname : "";
  var isLocalHost = hostname === "localhost" || hostname === "127.0.0.1" || hostname === "";

  var LOCAL_API_BASE_URL = "/api";
  var PRODUCTION_API_BASE_URL = "https://ip-172-31-28-81.tail833b27.ts.net/api";

  var existing = window.BOOKRENT_CONFIG || {};
  var resolvedApiUrl = existing.API_BASE_URL;
  if (typeof resolvedApiUrl !== "string") {
    resolvedApiUrl = isLocalHost ? LOCAL_API_BASE_URL : PRODUCTION_API_BASE_URL;
  }

  window.BOOKRENT_CONFIG = {
    API_BASE_URL: resolvedApiUrl,
    IS_LOCAL_ENVIRONMENT: isLocalHost,
  };
})();
