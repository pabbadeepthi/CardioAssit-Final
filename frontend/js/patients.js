document.addEventListener("DOMContentLoaded", async function () {
  var session = CA.requireRole("doctor");
  if (!session) return;

  var currentDoctorId = session.doctorId;
  var currentDoctorName = session.doctorName;

  if (/patient-details\.html/i.test(location.pathname)) {
    await renderPatientDetails();
    return;
  }

  CA.renderShell({
    role: "doctor",
    active: "patients",
    content:
      '<div class="page-header"><div><h1>Patients Directory</h1><p class="muted">Search and manage patients, review their medical reports, and initiate assessments.</p></div>' +
      '<a class="btn btn-primary" href="register.html?from=doctor">Register Patient</a></div>' +
      '<div id="pageAlert"></div>' +
      '<section class="card"><div class="form-grid">' +
      '<div class="field"><label for="searchInput">Search Patients</label><input id="searchInput" type="search" placeholder="Search by name, email, or ID"></div>' +
      '<div class="field"><label for="riskFilter">Risk Category</label><select id="riskFilter"><option value="">All Categories</option><option>HIGH</option><option>MODERATE</option><option>LOW</option></select></div>' +
      '<div class="field full"><label for="docFilter">Patient Assignment</label><select id="docFilter"><option value="">All Registered Patients</option><option value="mine">Assigned to Me (' + CA.escapeHtml(currentDoctorName || "Doctor") + ')</option></select></div>' +
      "</div><div class=\"table-wrap\" id=\"table\" style=\"margin-top:1rem\">Loading patients...</div></section>"
  });

  var result = await CA.apiRequest("GET", "/doctor/patients");
  var patients = result.data.success ? result.data.patients || [] : [];
  if (!result.data.success) {
    CA.setAlert("pageAlert", result.data.message || "Could not load patients.", "error");
  }

  function render() {
    var query = document.getElementById("searchInput").value.trim().toLowerCase();
    var risk = document.getElementById("riskFilter").value;
    var docFilter = document.getElementById("docFilter") ? document.getElementById("docFilter").value : "";

    var rows = patients.filter(function (p) {
      var hay = ((p.name || "") + " " + (p.id || "") + " " + (p.email || "") + " " + (p.doctor_name || "")).toLowerCase();
      var matchQuery = !query || hay.indexOf(query) !== -1;
      var matchRisk = !risk || String(p.riskLevel).toUpperCase() === risk;
      var matchDoc = true;
      if (docFilter === "mine") {
        matchDoc = (p.doctor_id && currentDoctorId && String(p.doctor_id) === String(currentDoctorId)) ||
                   (p.doctor_name && currentDoctorName && p.doctor_name.toLowerCase() === currentDoctorName.toLowerCase());
      }
      return matchQuery && matchRisk && matchDoc;
    });

    if (!rows.length) {
      document.getElementById("table").innerHTML = '<p class="empty">No matching patients found.</p>';
      return;
    }

    document.getElementById("table").innerHTML =
      "<table><thead><tr><th>ID</th><th>Name</th><th>Age / Gender</th><th>Assigned Doctor</th><th>Risk</th><th>Score</th><th>Reports</th><th>Last Visit</th><th>Actions</th></tr></thead><tbody>" +
      rows
        .map(function (p) {
          var repBadge = p.reportsCount
            ? "<span class='badge' style='background:#e8f4fd;color:#0b5cab'>" + p.reportsCount + " report" + (p.reportsCount > 1 ? "s" : "") + "</span>"
            : "<span class='muted small'>None</span>";

          var isMyPatient = (p.doctor_id && currentDoctorId && String(p.doctor_id) === String(currentDoctorId)) ||
                            (p.doctor_name && currentDoctorName && p.doctor_name.toLowerCase() === currentDoctorName.toLowerCase());

          var docBadge = p.doctor_name
            ? (isMyPatient 
                ? "<span class='badge' style='background:#e4f4ea;color:#1f6b3a'>⭐ Assigned to You</span>" 
                : "<span class='badge' style='background:#f0f0f0;color:#555'>" + CA.escapeHtml(p.doctor_name) + "</span>")
            : "<span class='muted small'>Unassigned</span>";

          return (
            "<tr><td>" +
            CA.escapeHtml(CA.shortId(p.id)) +
            "</td><td><strong>" +
            CA.escapeHtml(p.name) +
            "</strong><br><span class='muted small'>" + CA.escapeHtml(p.email) + "</span></td><td>" +
            CA.escapeHtml(p.age || "—") + " / " + CA.escapeHtml(p.gender || "—") +
            "</td><td>" +
            docBadge +
            "</td><td>" +
            CA.riskBadge(p.riskLevel) +
            "</td><td><strong>" +
            (p.riskScore == null ? "—" : p.riskScore + "%") +
            "</strong></td><td>" +
            repBadge +
            "</td><td>" +
            CA.formatDate(p.lastVisit) +
            '</td><td><div style="display:flex;gap:0.4rem"><a class="btn btn-secondary small" style="padding:0.25rem 0.55rem" href="patient-details.html?id=' +
            encodeURIComponent(p.id) +
            '">Details</a><a class="btn btn-primary small" style="padding:0.25rem 0.55rem" href="new-assessment.html?patientId=' +
            encodeURIComponent(p.id) +
            '">Assess</a></div></td></tr>'
          );
        })
        .join("") +
      "</tbody></table>";
  }

  document.getElementById("searchInput").addEventListener("input", render);
  document.getElementById("riskFilter").addEventListener("change", render);
  var docFilterEl = document.getElementById("docFilter");
  if (docFilterEl) docFilterEl.addEventListener("change", render);
  render();

  async function renderPatientDetails() {
    var id = new URLSearchParams(location.search).get("id");
    CA.renderShell({
      role: "doctor",
      active: "patients",
      content:
        '<div class="page-header"><div><h1>Patient Clinical Profile</h1><p class="muted">Comprehensive clinical view including model output, patient-uploaded medical reports, and doctor notes.</p></div>' +
        '<div style="display:flex;gap:0.5rem"><a class="btn btn-secondary" href="follow-ups.html">Schedule Follow-up</a><a class="btn btn-primary" href="new-assessment.html?patientId=' +
        encodeURIComponent(id || "") +
        '">Run Assessment</a></div></div><div id="pageAlert"></div><div id="detailRoot">Loading patient data...</div>'
    });
    if (!id) {
      CA.setAlert("pageAlert", "Missing patient id in URL.", "error");
      return;
    }
    
    // Fetch patient data from /doctor/patients
    var result = await CA.apiRequest("GET", "/doctor/patients");
    if (!result.data.success) {
      CA.setAlert("pageAlert", result.data.message || "Could not load patient details.", "error");
      return;
    }
    var patient = (result.data.patients || []).find(function (p) {
      return String(p.id) === String(id);
    });
    if (!patient) {
      document.getElementById("detailRoot").innerHTML =
        '<div class="alert alert-info">Patient record not found for ID: ' + CA.escapeHtml(id) + '</div>';
      return;
    }

    // Fetch reports uploaded for this patient
    var reports = [];
    try {
      var repRes = await CA.apiRequest("GET", "/reports?patient_id=" + encodeURIComponent(id));
      if (repRes.data && repRes.data.success) {
        reports = repRes.data.reports || [];
      }
    } catch (e) {
      console.warn("Could not fetch reports for patient:", e);
    }

    var vitals = patient.vitals || {};
    var shap = patient.shap || [];
    var visits = patient.visits || [];

    // Build Reports HTML
    var reportsSectionHtml = "";
    if (reports.length === 0) {
      reportsSectionHtml = '<p class="muted">No medical reports uploaded by this patient yet.</p>';
    } else {
      reportsSectionHtml = "<table><thead><tr><th>Date</th><th>Title</th><th>Type</th><th>Extracted Vitals</th><th>Notes</th><th>Action</th></tr></thead><tbody>" +
        reports.map(function(r) {
          var ext = r.extracted_values || {};
          var vitalsList = [];
          if (ext.bloodPressure) vitalsList.push("BP: " + ext.bloodPressure);
          if (ext.cholesterol) vitalsList.push("Chol: " + ext.cholesterol);
          if (ext.bloodSugar) vitalsList.push("Glucose: " + ext.bloodSugar);
          if (ext.heartRate) vitalsList.push("Pulse: " + ext.heartRate + " bpm");

          var viewBtn = r.has_file && r.stored_filename
            ? '<button type="button" class="btn btn-secondary small" style="padding:0.25rem 0.5rem" onclick="CA.viewReportFile(\'' + CA.escapeHtml(r.stored_filename) + '\')">📄 View File</button>'
            : '<span class="muted small">—</span>';

          return "<tr>" +
            "<td>" + CA.formatDate(r.report_date) + "</td>" +
            "<td><strong>" + CA.escapeHtml(r.title) + "</strong>" + (r.filename ? "<br><span class='muted small'>" + CA.escapeHtml(r.filename) + "</span>" : "") + "</td>" +
            "<td><span class='badge badge-soft'>" + CA.escapeHtml(r.report_type) + "</span></td>" +
            "<td>" + (vitalsList.length ? "<div style='display:flex;flex-wrap:wrap;gap:0.2rem'>" + vitalsList.map(function(v) { return "<span class='badge' style='background:#e8f4fd;color:#0b5cab'>" + CA.escapeHtml(v) + "</span>"; }).join("") + "</div>" : "<span class='muted small'>—</span>") + "</td>" +
            "<td>" + CA.escapeHtml(r.notes || "—") + "</td>" +
            "<td>" + viewBtn + "</td>" +
            "</tr>";
        }).join("") + "</tbody></table>";
    }

    var consultingDoc = patient.doctor_name ? (patient.doctor_name + (patient.doctor_specialty ? " (" + patient.doctor_specialty + ")" : "")) : "Unassigned";

    document.getElementById("detailRoot").innerHTML =
      '<div class="grid grid-4">' +
      info("Patient Name", patient.name) +
      info("Patient ID", CA.shortId(patient.id)) +
      info("Age & Gender", (patient.age || "—") + " yrs / " + (patient.gender || "—")) +
      info("Consulting Doctor", consultingDoc) +
      '</div>' +

      '<div class="grid grid-3" style="margin-top:1rem">' +
      '<article class="stat-card highlight"><div class="label">Latest Risk Score</div><div class="value">' + (patient.riskScore == null ? "—" : patient.riskScore + "%") + '</div></article>' +
      '<article class="stat-card"><div class="label">Risk Category</div><div class="value">' + CA.riskBadge(patient.riskLevel) + '</div></article>' +
      info("Case Priority", patient.priority || "Normal Priority") +
      '</div>' +

      // Medical Reports Card
      '<section class="card" style="margin-top:1.25rem">' +
      '<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:0.75rem">' +
      '<div><h2 style="margin:0">📄 Uploaded Medical Reports & Lab Results (' + reports.length + ')</h2><p class="muted small" style="margin:0.2rem 0 0">Reports submitted by the patient with OCR/PDF-extracted clinical findings.</p></div>' +
      '<a href="reports.html" class="btn btn-ghost small">Upload for this patient &rarr;</a>' +
      '</div>' +
      '<div class="table-wrap">' + reportsSectionHtml + '</div>' +
      '</section>' +

      '<div class="grid grid-2" style="margin-top:1.25rem">' +
      '<section class="card"><h2>Recorded Health Information</h2>' +
      "<p><strong>Blood Pressure:</strong> " + CA.escapeHtml(vitals.bp || "—") + "</p>" +
      "<p><strong>Heart Rate:</strong> " + CA.escapeHtml(vitals.heartRate || "—") + "</p>" +
      "<p><strong>Cholesterol:</strong> " + CA.escapeHtml(String(vitals.cholesterol || "—")) + "</p>" +
      "<p><strong>Blood Sugar:</strong> " + CA.escapeHtml(vitals.bloodSugar || "—") + "</p></section>" +
      
      '<section class="card"><h2>SHAP Contributing Factors</h2>' +
      (shap.length
        ? shap
            .map(function (item) {
              return (
                '<div class="shap-row"><div class="meta"><span>' +
                CA.escapeHtml(item.factor) +
                "</span><span>" +
                CA.escapeHtml(item.level || "") +
                '</span></div><div class="bar"><span style="width:' +
                Math.min(100, Number(item.contribution) || 0) +
                '%"></span></div></div>'
              );
            })
            .join("")
        : "<p class=\"muted\">No SHAP values recorded yet.</p>") +
      '</section></div>' +

      '<section class="card" style="margin-top:1.25rem"><h2>Assessment History</h2>' +
      (visits.length
        ? "<div class='table-wrap'><table><thead><tr><th>Date</th><th>Risk Score</th><th>Category</th></tr></thead><tbody>" +
          visits
            .map(function (v) {
              return (
                "<tr><td>" +
                CA.formatDate(v.date) +
                "</td><td><strong>" +
                (v.risk == null ? "—" : v.risk + "%") +
                "</strong></td><td>" +
                CA.riskBadge(v.level) +
                "</td></tr>"
              );
            })
            .join("") +
          "</tbody></table></div>"
        : "<p class=\"muted\">No prior assessments on record.</p>") +
      "</section>" +

      // Doctor Clinical Review Form
      '<section class="card" style="margin-top:1.25rem">' +
      '<h2>Doctor Clinical Review & Notes</h2>' +
      '<p class="muted small">Record clinical notes and update the review status. These notes are saved directly in MongoDB and visible to the patient on their dashboard.</p>' +
      '<form id="reviewForm"><div class="field full"><label for="notes">Clinical Notes</label><textarea id="notes" name="notes" placeholder="Enter clinical notes, prescribed interventions, follow-up advice...">' +
      CA.escapeHtml(patient.clinicalNotes || "") +
      '</textarea></div><div class="field" style="margin-top:0.75rem"><label for="status">Review Status</label><select id="status" name="status">' +
      option("Pending", patient.doctorReview) +
      option("Reviewed", patient.doctorReview) +
      option("Completed", patient.doctorReview) +
      '</select></div><div style="margin-top:1rem"><button class="btn btn-primary" type="submit">Save Clinical Review</button></div></form></section>' +
      CA.disclaimerHtml();

    document.getElementById("reviewForm").addEventListener("submit", async function (event) {
      event.preventDefault();
      var save = await CA.apiRequest("POST", "/doctor/review", {
        patientId: patient.id,
        notes: document.getElementById("notes").value,
        status: document.getElementById("status").value
      });
      if (!save.data.success) {
        CA.setAlert("pageAlert", save.data.message || "Could not save review.", "error");
        return;
      }
      CA.showToast(save.data.message || "Review saved successfully!");
    });
  }

  function info(label, value) {
    return (
      '<article class="stat-card"><div class="label">' +
      label +
      '</div><div class="value" style="font-size:1.1rem;word-break:break-word">' +
      value +
      "</div></article>"
    );
  }

  function option(value, current) {
    return "<option" + (String(current) === value ? " selected" : "") + ">" + value + "</option>";
  }
});
