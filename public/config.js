// BOOKRENT Front-End Runtime Configuration
// Frontend dan backend berjalan dalam satu Vercel Project (same-origin),
// sehingga baik lingkungan lokal maupun production memanggil relative URL "/api".
// Jangan menaruh URL eksternal lama, localhost production, atau secret/kredensial di file ini.
(function configureBookrent() {
  var hostname = window.location && window.location.hostname ? window.location.hostname : "";
  var isLocalHost = hostname === "localhost" || hostname === "127.0.0.1" || hostname === "";

  var LOCAL_API_BASE_URL = "/api";
  var PRODUCTION_API_BASE_URL = "/api";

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
