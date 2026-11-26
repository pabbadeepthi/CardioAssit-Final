document.addEventListener("DOMContentLoaded", function () {
  var session = CA.getSession();
  if (session.role !== "doctor" && session.role !== "patient") {
    location.href = "login.html";
    return;
  }

  var patientId = new URLSearchParams(location.search).get("patientId") || (session.patient && (session.patient.id || session.patient._id));
  var result = CA.getLastAssessment(patientId);

  CA.renderShell({
    role: session.role,
    active: "assessment",
    content:
      '<div class="page-header"><div><h1>Assessment Results</h1><p class="muted">XGBoost model evaluation and SHAP explainability insights. Clinical decision support only.</p></div>' +
      '<div style="display:flex;gap:0.5rem">' +
      '<a class="btn btn-secondary" href="' + (session.role === "doctor" ? "doctor-dashboard.html" : "patient-dashboard.html") + '">Back to Dashboard</a>' +
      '<a class="btn btn-primary" href="new-assessment.html' + (session.role === "doctor" ? "?patientId=" + encodeURIComponent(patientId || "") : "") + '">New Assessment</a>' +
      '</div></div>' +
      '<div id="resultsRoot"></div>' +
      CA.disclaimerHtml()
  });

  var root = document.getElementById("resultsRoot");
  if (!result) {
    root.innerHTML =
      '<div class="alert alert-info">No assessment result found in current session for this patient. Please run a new assessment.</div>';
    return;
  }

  var shap = result.factors || result.shap_factors || result.shap || [];
  var concerns = result.concerns || result.concernList || [];
  var priority = result.priority || "Normal Priority";

  root.innerHTML =
    '<div class="grid grid-3">' +
    '<article class="stat-card highlight"><div class="label">Predicted Risk Score</div><div class="value">' +
    (result.riskScore == null ? "—" : result.riskScore + "%") +
    '</div><p class="small muted">ML estimated probability</p></article>' +
    '<article class="stat-card"><div class="label">Risk Category</div><div class="value">' +
    CA.riskBadge(result.riskLevel) +
    '</div><p class="small muted">Categorized cardiovascular risk</p></article>' +
    '<article class="stat-card"><div class="label">Case Priority</div><div class="value" style="font-size:1.35rem;font-weight:700;color:var(--terracotta)">' +
    CA.escapeHtml(priority) +
    '</div><p class="small muted">Triage workflow status</p></article>' +
    "</div>" +
    '<div class="grid grid-2" style="margin-top:1.25rem">' +
    '<section class="card"><h2>Key Contributing Factors (SHAP)</h2><p class="muted small">Features having the strongest influence on this prediction.</p>' +
    (shap.length
      ? shap
          .map(function (item) {
            var val = Number(item.contribution) || 0;
            var width = Math.min(100, Math.max(15, Math.round(Math.abs(val) * (Math.abs(val) > 1 ? 1 : 100))));
            return (
              '<div class="shap-row"><div class="meta"><span><strong>' +
              CA.escapeHtml(item.factor) +
              "</strong></span><span>" +
              CA.escapeHtml(item.level || "") +
              '</span></div><div class="bar"><span style="width:' +
              width +
              '%"></span></div></div>'
            );
          })
          .join("")
      : '<p class="muted">No SHAP factors were generated for this result.</p>') +
    "</section>" +
    '<section class="card"><h2>Reported Clinical Concerns</h2><p class="muted small">Symptoms detected that require clinical attention.</p>' +
    (concerns.length
      ? "<ul>" + concerns.map(function (c) { return "<li><strong>" + CA.escapeHtml(c) + "</strong></li>"; }).join("") + "</ul>"
      : "<p class=\"muted\">No active symptoms or concerns flagged for this assessment.</p>") +
    '<p class="small muted" style="margin-top:1rem">Note: Symptom detection is separated from the XGBoost prediction for independent clinical review.</p></section>' +
    "</div>";
});
