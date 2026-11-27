(function () {
  "use strict";

  var DISCLAIMER =
    "CardioAssist provides AI-assisted risk assessment and clinical decision support. It does not replace a doctor's diagnosis or clinical judgment. The final clinical decision belongs to the doctor.";

  function inPages() {
    return /[\\/]pages[\\/]/.test(location.pathname);
  }

  function asset(path) {
    return (inPages() ? "../" : "") + path;
  }

  function pageHref(file) {
    return inPages() ? file : "pages/" + file;
  }

  function homeHref() {
    return inPages() ? "../index.html" : "index.html";
  }

  function apiBase() {
    var PROD_FALLBACK = "https://cardioassit-final.onrender.com/api";

    // 1. Check window.CARDIOASSIST_CONFIG
    if (window.CARDIOASSIST_CONFIG) {
      // Deployed public domains (Cloudflare Pages, etc.) MUST ALWAYS use the production API
      if (!window.CARDIOASSIST_CONFIG.isLocal) {
        return (window.CARDIOASSIST_CONFIG.productionApiBase || PROD_FALLBACK).replace(/\/$/, "");
      }
      // Local development environment
      if (window.CARDIOASSIST_CONFIG.apiBase) {
        return window.CARDIOASSIST_CONFIG.apiBase.replace(/\/$/, "");
      }
    }

    // 2. Hostname check if CARDIOASSIST_CONFIG is not yet loaded
    var isLocalHost = Boolean(
      location.hostname === "localhost" ||
      location.hostname === "127.0.0.1" ||
      location.hostname === "0.0.0.0" ||
      location.protocol === "file:"
    );

    if (isLocalHost) {
      var devOverride = localStorage.getItem("ca_dev_api_base");
      return (devOverride || "http://localhost:5005/api").replace(/\/$/, "");
    }

    // 3. For any public deployed domain, never use localhost
    return PROD_FALLBACK;
  }

  function apiUrl(path) {
    var base = apiBase();
    var cleanPath = path.charAt(0) === "/" ? path : "/" + path;
    return base + cleanPath;
  }

  async function viewReportFile(storedFilename) {
    if (!storedFilename) return;
    var token = localStorage.getItem("ca_token");
    if (!token) {
      showToast("Authentication required. Please sign in to view documents.");
      return;
    }
    try {
      showToast("Loading report document securely...");
      var res = await fetch(apiUrl("/reports/file/" + encodeURIComponent(storedFilename)), {
        headers: { "Authorization": "Bearer " + token }
      });
      if (res.status === 401) {
        handleUnauthorized();
        return;
      }
      if (!res.ok) {
        var err = await res.json().catch(function () { return {}; });
        showToast(err.message || "Failed to load report (Access Denied).");
        return;
      }
      var blob = await res.blob();
      var contentType = res.headers.get("content-type") || "application/pdf";
      var fileBlob = new Blob([blob], { type: contentType });
      var fileUrl = URL.createObjectURL(fileBlob);
      window.open(fileUrl, "_blank");
    } catch (err) {
      showToast("Error retrieving report document: " + err.message);
    }
  }

  function handleUnauthorized() {
    localStorage.removeItem("ca_token");
    localStorage.removeItem("ca_role");
    localStorage.removeItem("ca_patient_data");
    localStorage.removeItem("ca_doctor_id");
    localStorage.removeItem("ca_doctor_email");
    localStorage.removeItem("ca_doctor_name");
    
    // Only redirect if not already on login or register page
    if (!/login\.html|register\.html/.test(location.pathname)) {
      location.href = pageHref("login.html") + "?expired=1";
    }
  }

  async function apiRequest(method, path, body) {
    var controller = new AbortController();
    var timer = setTimeout(function () {
      controller.abort();
    }, 15000);
    
    var headers = { "Content-Type": "application/json" };
    var token = localStorage.getItem("ca_token");
    if (token) {
      headers["Authorization"] = "Bearer " + token;
    }
    
    var options = {
      method: method,
      headers: headers,
      signal: controller.signal
    };
    if (body !== undefined) options.body = JSON.stringify(body);
    var response;
    try {
      response = await fetch(apiUrl(path), options);
      clearTimeout(timer);
    } catch (err) {
      clearTimeout(timer);
      return {
        ok: false,
        status: 0,
        data: {
          success: false,
          message: "Cannot reach backend at " + apiBase() + ". Please ensure backend service is running."
        }
      };
    }
    
    if (response.status === 401) {
      handleUnauthorized();
    }
    
    var data = {};
    try {
      data = await response.json();
    } catch (err) {
      data = { success: false, message: "The server returned an unexpected response." };
    }
    return { ok: response.ok, status: response.status, data: data };
  }

  async function apiUpload(path, formData) {
    var controller = new AbortController();
    var timer = setTimeout(function () {
      controller.abort();
    }, 30000);
    
    var headers = {};
    var token = localStorage.getItem("ca_token");
    if (token) {
      headers["Authorization"] = "Bearer " + token;
    }
    
    var options = {
      method: "POST",
      headers: headers,
      body: formData,
      signal: controller.signal
    };
    
    var response;
    try {
      response = await fetch(apiUrl(path), options);
      clearTimeout(timer);
    } catch (err) {
      clearTimeout(timer);
      return {
        ok: false,
        status: 0,
        data: {
          success: false,
          message: "Network error during upload to " + apiBase() + "."
        }
      };
    }
    
    if (response.status === 401) {
      handleUnauthorized();
    }
    
    var data = {};
    try {
      data = await response.json();
    } catch (err) {
      data = { success: false, message: "Server returned an unexpected response." };
    }
    return { ok: response.ok, status: response.status, data: data };
  }

  function getSession() {
    return {
      token: localStorage.getItem("ca_token"),
      role: localStorage.getItem("ca_role"),
      patient: safeParse(localStorage.getItem("ca_patient_data")),
      doctorId: localStorage.getItem("ca_doctor_id"),
      doctorEmail: localStorage.getItem("ca_doctor_email"),
      doctorName: localStorage.getItem("ca_doctor_name")
    };
  }

  function safeParse(value) {
    if (!value) return null;
    try {
      return JSON.parse(value);
    } catch (err) {
      return null;
    }
  }

  function requireRole(role) {
    var session = getSession();
    if (!session.token || session.role !== role) {
      location.href = pageHref("login.html") + "?role=" + encodeURIComponent(role);
      return null;
    }
    return session;
  }

  async function logout() {
    var token = localStorage.getItem("ca_token");
    if (token) {
      try {
        await apiRequest("POST", "/logout");
      } catch (e) {
        console.warn("Server logout notification:", e);
      }
    }
    localStorage.removeItem("ca_token");
    localStorage.removeItem("ca_role");
    localStorage.removeItem("ca_patient_data");
    localStorage.removeItem("ca_doctor_id");
    localStorage.removeItem("ca_doctor_email");
    localStorage.removeItem("ca_doctor_name");
    location.href = homeHref();
  }

  function riskClass(level) {
    var key = String(level || "UNKNOWN").toUpperCase();
    if (key === "HIGH") return "badge-high";
    if (key === "MODERATE") return "badge-moderate";
    if (key === "LOW") return "badge-low";
    return "badge-unknown";
  }

  function riskBadge(level) {
    var text = level ? String(level).toUpperCase() : "UNKNOWN";
    return '<span class="badge ' + riskClass(level) + '">' + escapeHtml(text) + "</span>";
  }

  function escapeHtml(value) {
    return String(value == null ? "" : value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function formatDate(value) {
    if (!value) return "—";
    var date = new Date(value);
    if (isNaN(date.getTime())) return String(value);
    return date.toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" });
  }

  function shortId(id) {
    if (!id) return "—";
    if (String(id).length > 10) return "CA-" + String(id).slice(-6).toUpperCase();
    return String(id);
  }

  function showToast(message) {
    var existing = document.querySelector(".toast");
    if (existing) existing.remove();
    var el = document.createElement("div");
    el.className = "toast";
    el.textContent = message;
    document.body.appendChild(el);
    setTimeout(function () {
      el.remove();
    }, 3200);
  }

  function setAlert(id, message, type) {
    var el = document.getElementById(id);
    if (!el) return;
    if (!message) {
      el.className = "alert hidden";
      el.textContent = "";
      return;
    }
    el.className = "alert alert-" + (type || "info");
    el.textContent = message;
  }

  function disclaimerHtml() {
    return '<p class="disclaimer">' + escapeHtml(DISCLAIMER) + "</p>";
  }

  var doctorNav = [
    { id: "dashboard", href: "doctor-dashboard.html", label: "Dashboard" },
    { id: "patients", href: "doctor-patients.html", label: "Patients" },
    { id: "assessment", href: "new-assessment.html", label: "New assessment" },
    { id: "followups", href: "follow-ups.html", label: "Follow-ups" },
    { id: "reports", href: "reports.html", label: "Reports" },
    { id: "model", href: "model-analysis.html", label: "Model analysis" }
  ];

  var patientNav = [
    { id: "dashboard", href: "patient-dashboard.html", label: "Dashboard" },
    { id: "assessment", href: "new-assessment.html", label: "New assessment" },
    { id: "history", href: "patient-history.html", label: "History" },
    { id: "profile", href: "patient-profile.html", label: "Profile" },
    { id: "reports", href: "reports.html", label: "Reports" }
  ];

  function renderShell(options) {
    var session = getSession();
    var name =
      options.role === "doctor"
        ? session.doctorName || "Doctor"
        : (session.patient && session.patient.name) || "Patient";
    var nav = options.role === "doctor" ? doctorNav : patientNav;
    var links = nav
      .map(function (item) {
        var active = item.id === options.active ? " active" : "";
        var note = item.note ? '<span class="nav-note">' + item.note + "</span>" : "";
        return (
          '<li><a class="' +
          active.trim() +
          '" href="' +
          pageHref(item.href) +
          '">' +
          item.label +
          note +
          "</a></li>"
        );
      })
      .join("");

    document.body.innerHTML =
      '<div class="overlay" id="sidebarOverlay"></div>' +
      '<div class="app-shell">' +
      '<aside class="sidebar" id="sidebar">' +
      '<a class="brand" href="' +
      homeHref() +
      '"><img src="' +
      asset("assets/images/logo.svg") +
      '" alt=""><div><strong>CardioAssist</strong><span>' +
      (options.role === "doctor" ? "Doctor portal" : "Patient portal") +
      "</span></div></a>" +
      '<ul class="nav-list">' +
      links +
      "</ul>" +
      '<div class="sidebar-foot"><p class="small muted">' +
      escapeHtml(name) +
      '</p><button class="btn btn-secondary" id="logoutBtn" type="button">Sign out</button></div>' +
      "</aside>" +
      '<main><div class="topbar"><button class="menu-btn" id="menuBtn" type="button">Menu</button></div>' +
      '<div class="ecg-strip" aria-hidden="true"></div>' +
      '<div class="page" id="pageRoot">' +
      options.content +
      "</div></main></div>";

    document.getElementById("logoutBtn").addEventListener("click", logout);
    document.getElementById("menuBtn").addEventListener("click", function () {
      document.getElementById("sidebar").classList.toggle("open");
      document.getElementById("sidebarOverlay").classList.toggle("show");
    });
    document.getElementById("sidebarOverlay").addEventListener("click", function () {
      document.getElementById("sidebar").classList.remove("open");
      this.classList.remove("show");
    });
    pingHealth();
  }

  async function pingHealth() {
    // Health status removed per user request
  }

  function saveLastAssessment(patientId, assessment) {
    localStorage.setItem("ca_last_assessment_" + patientId, JSON.stringify(assessment));
  }

  function getLastAssessment(patientId) {
    return safeParse(localStorage.getItem("ca_last_assessment_" + patientId));
  }

  window.CA = {
    DISCLAIMER: DISCLAIMER,
    asset: asset,
    pageHref: pageHref,
    homeHref: homeHref,
    apiBase: apiBase,
    apiUrl: apiUrl,
    apiRequest: apiRequest,
    apiUpload: apiUpload,
    viewReportFile: viewReportFile,
    getSession: getSession,
    requireRole: requireRole,
    logout: logout,
    riskBadge: riskBadge,
    escapeHtml: escapeHtml,
    formatDate: formatDate,
    shortId: shortId,
    showToast: showToast,
    setAlert: setAlert,
    disclaimerHtml: disclaimerHtml,
    renderShell: renderShell,
    pingHealth: pingHealth,
    saveLastAssessment: saveLastAssessment,
    getLastAssessment: getLastAssessment
  };
})();
