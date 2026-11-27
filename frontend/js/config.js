// CardioAssist Global Frontend Configuration
// Production Backend: https://cardioassit-final.onrender.com/api
(function () {
  "use strict";

  var PRODUCTION_API_BASE = "https://cardioassit-final.onrender.com/api";
  var LOCAL_DEV_API_BASE = "http://localhost:5005/api";

  // Check if current hostname is local development
  var isLocalDev = Boolean(
    location.hostname === "localhost" ||
    location.hostname === "127.0.0.1" ||
    location.hostname === "0.0.0.0" ||
    location.protocol === "file:"
  );

  // In local development ONLY, allow developer override via ca_dev_api_base
  // In production (Cloudflare Pages or any public domain), ALWAYS use PRODUCTION_API_BASE
  var activeApiBase;
  if (isLocalDev) {
    var devOverride = localStorage.getItem("ca_dev_api_base");
    activeApiBase = devOverride ? devOverride.replace(/\/$/, "") : LOCAL_DEV_API_BASE;
  } else {
    activeApiBase = PRODUCTION_API_BASE;
  }

  window.CARDIOASSIST_CONFIG = {
    productionApiBase: PRODUCTION_API_BASE,
    localDevApiBase: LOCAL_DEV_API_BASE,
    apiBase: activeApiBase,
    isLocal: isLocalDev
  };
})();
