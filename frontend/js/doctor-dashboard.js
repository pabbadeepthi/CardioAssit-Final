document.addEventListener("DOMContentLoaded", async function () {
  var session = CA.requireRole("doctor");
  if (!session) return;

  var currentDoctorId = session.doctorId;
  var currentDoctorName = session.doctorName;

  CA.renderShell({
    role: "doctor",
    active: "dashboard",
    content:
      '<div class="page-header">' +
        '<div>' +
          '<h1>Case overview & Clinical Dashboard</h1>' +
          '<p class="muted">Welcome, ' + CA.escapeHtml(currentDoctorName || "Doctor") + '. Monitor patient risk categories, review assigned patients, and track newly submitted reports.</p>' +
        '</div>' +
        '<div style="display:flex;gap:0.5rem">' +
          '<a class="btn btn-secondary" href="reports.html">All Medical Reports</a>' +
          '<a class="btn btn-primary" href="new-assessment.html">New Assessment</a>' +
        '</div>' +
      '</div>' +
      '<div id="pageAlert"></div>' +
      '<p class="muted" id="loadingNote">Loading cases and clinical records...</p>' +
      '<div class="grid grid-4" id="stats"></div>' +
      
      '<div class="grid grid-2" style="margin-top:1.25rem">' +
        '<section class="card"><h2>Recent Patient Cases</h2><div class="table-wrap" id="recentTable"></div></section>' +
        '<section class="card"><h2>Risk Distribution</h2><p class="muted small">Counts of Low, Moderate, and High from the latest assessment per case.</p><div id="riskMix"></div></section>' +
      '</div>' +

      // Recent Patient Reports Section for Doctors
      '<section class="card" style="margin-top:1.25rem">' +
        '<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:0.75rem">' +
          '<div>' +
            '<h2 style="margin:0">📄 Recent Medical Reports Uploaded by Patients</h2>' +
            '<p class="muted small" style="margin:0.2rem 0 0">Reports automatically processed with extracted vitals ready for clinical review.</p>' +
          '</div>' +
          '<a href="reports.html" class="btn btn-ghost small">View all reports &rarr;</a>' +
        '</div>' +
        '<div class="table-wrap" id="doctorReportsTable">Loading reports...</div>' +
      '</section>' +

      CA.disclaimerHtml()
  });

  // 1. Fetch Patients
  var result = await CA.apiRequest("GET", "/doctor/patients");
  var loadingNote = document.getElementById("loadingNote");
  if (loadingNote) loadingNote.remove();
  
  if (!result.data.success) {
    CA.setAlert("pageAlert", result.data.message || "Could not load patient cases.", "error");
    document.getElementById("stats").innerHTML = "";
    document.getElementById("recentTable").innerHTML =
      '<p class="empty">No cases to show until the backend is connected.</p>';
  } else {
    var patients = result.data.patients || [];
    window.CA_DOCTOR_PATIENTS = patients;
    var high = patients.filter(function (p) { return String(p.riskLevel).toUpperCase() === "HIGH"; }).length;
    var moderate = patients.filter(function (p) { return String(p.riskLevel).toUpperCase() === "MODERATE"; }).length;
    var low = patients.filter(function (p) { return String(p.riskLevel).toUpperCase() === "LOW"; }).length;
    
    var myPatientsCount = patients.filter(function (p) {
      return (p.doctor_id && currentDoctorId && String(p.doctor_id) === String(currentDoctorId)) ||
             (p.doctor_name && currentDoctorName && p.doctor_name.toLowerCase() === currentDoctorName.toLowerCase());
    }).length;

    document.getElementById("stats").innerHTML =
      stat("Total Patients", result.data.total_patients ?? patients.length) +
      stat("Assigned to You", myPatientsCount, true) +
      stat("High Risk Cases", high) +
      stat("Moderate Risk", moderate);

    document.getElementById("riskMix").innerHTML =
      bar("High", high, patients.length) +
      bar("Moderate", moderate, patients.length) +
      bar("Low", low, patients.length);

    if (!patients.length) {
      document.getElementById("recentTable").innerHTML =
        '<p class="empty">No patient cases found. Register a new patient or run an assessment to start.</p>';
    } else {
      var rows = patients
        .slice(0, 8)
        .map(function (p) {
          var isMyPatient = (p.doctor_id && currentDoctorId && String(p.doctor_id) === String(currentDoctorId)) ||
                            (p.doctor_name && currentDoctorName && p.doctor_name.toLowerCase() === currentDoctorName.toLowerCase());

          var docTag = isMyPatient ? "<span class='badge' style='background:#e4f4ea;color:#1f6b3a'>⭐ Your Patient</span>" : (p.doctor_name ? "<span class='badge' style='background:#f5f5f5;color:#555'>" + CA.escapeHtml(p.doctor_name) + "</span>" : "<span class='muted small'>Unassigned</span>");

          return (
            "<tr><td><strong>" +
            CA.escapeHtml(p.name) +
            "</strong><br><span class='muted small'>" + CA.shortId(p.id) + "</span></td><td>" +
            docTag +
            "</td><td>" +
            CA.riskBadge(p.riskLevel) +
            "</td><td>" +
            (p.riskScore == null ? "—" : CA.escapeHtml(p.riskScore) + "%") +
            "</td><td>" +
            (p.reportsCount ? "<span class='badge' style='background:#e8f4fd;color:#0b5cab'>" + p.reportsCount + " report" + (p.reportsCount > 1 ? "s" : "") + "</span>" : "<span class='muted small'>None</span>") +
            '</td><td><a class="btn btn-secondary small" style="padding:0.25rem 0.6rem" href="patient-details.html?id=' +
            encodeURIComponent(p.id) +
            '">Open Details</a></td></tr>'
          );
        })
        .join("");
      document.getElementById("recentTable").innerHTML =
        "<table><thead><tr><th>Patient</th><th>Doctor</th><th>Risk</th><th>Risk Score</th><th>Reports</th><th>Action</th></tr></thead><tbody>" +
        rows +
        "</tbody></table>";
    }
  }

  // 2. Fetch Recent Reports for Doctor Dashboard
  try {
    var reportsRes = await CA.apiRequest("GET", "/reports");
    var reportsEl = document.getElementById("doctorReportsTable");
    if (reportsRes.data.success && reportsRes.data.reports && reportsRes.data.reports.length > 0) {
      var recentReps = reportsRes.data.reports.slice(0, 5);
      reportsEl.innerHTML = "<table><thead><tr><th>Date</th><th>Patient</th><th>Title</th><th>Type</th><th>Extracted Vitals</th><th>Action</th></tr></thead><tbody>" +
        recentReps.map(function (r) {
          var ext = r.extracted_values || {};
          var vitals = [];
          if (ext.bloodPressure) vitals.push("BP: " + ext.bloodPressure);
          if (ext.cholesterol) vitals.push("Chol: " + ext.cholesterol);
          if (ext.bloodSugar) vitals.push("Sugar: " + ext.bloodSugar);

          var viewBtn = r.has_file && r.stored_filename
            ? '<button type="button" class="btn btn-secondary small" style="padding:0.25rem 0.5rem" onclick="CA.viewReportFile(\'' + CA.escapeHtml(r.stored_filename) + '\')">📄 View</button>'
            : '';

          return "<tr>" +
            "<td>" + CA.formatDate(r.report_date) + "</td>" +
            "<td><strong>" + CA.escapeHtml(r.patient_name || CA.shortId(r.patient_id)) + "</strong></td>" +
            "<td>" + CA.escapeHtml(r.title) + "</td>" +
            "<td><span class='badge badge-soft'>" + CA.escapeHtml(r.report_type) + "</span></td>" +
            "<td>" + (vitals.length ? "<span class='badge' style='background:#e8f4fd;color:#0b5cab'>" + CA.escapeHtml(vitals.join(", ")) + "</span>" : "<span class='muted small'>—</span>") + "</td>" +
            "<td><div style='display:flex;gap:0.4rem'>" + viewBtn + '<a href="new-assessment.html?patientId=' + encodeURIComponent(r.patient_id) + '" class="btn btn-ghost small" style="padding:0.25rem 0.5rem">Assess</a></div></td>' +
            "</tr>";
        }).join("") + "</tbody></table>";
    } else {
      reportsEl.innerHTML = '<p class="empty">No uploaded reports to display.</p>';
    }
  } catch (err) {
    console.warn("Could not load reports for doctor dashboard:", err);
  }

  function stat(label, value, highlight) {
    return (
      '<article class="stat-card' +
      (highlight ? " highlight" : "") +
      '"><div class="label">' +
      label +
      '</div><div class="value">' +
      value +
      "</div></article>"
    );
  }

  function bar(label, count, total) {
    var pct = total ? Math.round((count / total) * 100) : 0;
    return (
      '<div class="shap-row"><div class="meta"><span>' +
      label +
      "</span><span>" +
      count +
      "</span></div><div class=\"bar\"><span style=\"width:" +
      pct +
      '%"></span></div></div>'
    );
  }
});
