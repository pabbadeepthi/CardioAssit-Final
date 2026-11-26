document.addEventListener("DOMContentLoaded", async function () {
  var session = CA.getSession();
  if (!CA.requireRole(session.role)) return;

  var isDoctor = session.role === "doctor";
  var currentPatientId = session.patient ? (session.patient.id || session.patient._id) : "";
  
  var patientSelectHtml = isDoctor 
    ? '<div class="field"><label for="patientSelect">Select Patient</label><select id="patientSelect" required><option value="">-- Choose Patient --</option></select></div>'
    : '<input type="hidden" id="patientSelect" value="' + CA.escapeHtml(currentPatientId) + '">';

  CA.renderShell({
    role: session.role,
    active: "reports",
    content:
      '<div class="page-header">' +
        '<div>' +
          '<h1>Medical Reports & Lab Documents</h1>' +
          '<p class="muted">' + (isDoctor ? 'Review medical reports uploaded by patients or add clinical documents.' : 'Upload your medical reports. They are automatically analyzed and synced with your consulting doctor.') + '</p>' +
        '</div>' +
        '<a class="btn btn-primary" href="new-assessment.html">Run Assessment</a>' +
      '</div>' +
      '<div id="pageAlert"></div>' +

      // Upload Form Section
      '<section class="card" style="margin-bottom:1.5rem;border:1px solid var(--beige)">' +
        '<h2>📤 ' + (isDoctor ? 'Upload Clinical Report for Patient' : 'Upload Your Medical Report') + '</h2>' +
        '<p class="muted small">Supports <strong>PDF, JPG, PNG</strong>. Our system parses key vitals (Blood Pressure, Cholesterol, Blood Sugar) for cross-checking.</p>' +
        '<form id="reportForm"><div class="form-grid">' +
          patientSelectHtml +
          '<div class="field"><label for="title">Report Title</label><input type="text" id="title" placeholder="e.g. Lipid Profile, ECG Report, Blood Test" required></div>' +
          '<div class="field"><label for="reportType">Report Type</label><select id="reportType"><option>Blood Test</option><option>ECG / Echo</option><option>Lipid Profile</option><option>Imaging / Scan</option><option>General Health Checkup</option></select></div>' +
          '<div class="field"><label for="reportDate">Date of Report</label><input type="date" id="reportDate" required></div>' +
          '<div class="field full"><label for="reportFile">Upload File (PDF, JPG, PNG)</label><input type="file" id="reportFile" accept=".pdf,image/jpeg,image/png" required></div>' +
          '<div class="field full"><label for="notes">Clinical Remarks / Notes (Optional)</label><textarea id="notes" placeholder="Key observations, diagnostic impressions, fasting status..."></textarea></div>' +
        '</div>' +
        '<div style="margin-top:1rem;display:flex;align-items:center;gap:1rem">' +
          '<button type="submit" class="btn btn-primary" id="uploadBtn">Upload & Analyze Report</button>' +
          '<span class="small muted" id="uploadStatus"></span>' +
        '</div></form>' +
      '</section>' +

      // Stored Reports Section
      '<section class="card">' +
        '<div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:1rem;margin-bottom:0.75rem">' +
          '<h2 style="margin:0">Stored Medical Reports</h2>' +
          (isDoctor ? '<div style="display:flex;gap:0.5rem;align-items:center"><label class="small muted" for="filterPatient">Filter by Patient:</label><select id="filterPatient" style="font-size:0.85rem;padding:0.35rem 0.6rem"><option value="">All Patients</option></select></div>' : '') +
        '</div>' +
        '<div class="table-wrap" id="reportsTable">Loading reports...</div>' +
      '</section>'
  });

  // Set default date to today
  var dateEl = document.getElementById("reportDate");
  if (dateEl) dateEl.value = new Date().toISOString().split("T")[0];

  var allPatients = [];

  // Load patients for doctor dropdowns
  if (isDoctor) {
    try {
      var patientsRes = await CA.apiRequest("GET", "/doctor/patients");
      if (patientsRes.data.success && patientsRes.data.patients) {
        allPatients = patientsRes.data.patients;
        var select = document.getElementById("patientSelect");
        var filter = document.getElementById("filterPatient");

        allPatients.forEach(function(p) {
          var label = p.name + " (" + CA.shortId(p.id) + ")";
          if (select) {
            var opt = document.createElement("option");
            opt.value = p.id;
            opt.textContent = label;
            select.appendChild(opt);
          }
          if (filter) {
            var fOpt = document.createElement("option");
            fOpt.value = p.id;
            fOpt.textContent = label;
            filter.appendChild(fOpt);
          }
        });

        if (filter) {
          filter.addEventListener("change", function () {
            loadReports(filter.value);
          });
        }
      }
    } catch (e) {
      console.warn("Could not load doctor patients dropdown:", e);
    }
  }

  // Handle Form Submission
  var form = document.getElementById("reportForm");
  if (form) {
    form.addEventListener("submit", async function (e) {
      e.preventDefault();
      var btn = document.getElementById("uploadBtn");
      var status = document.getElementById("uploadStatus");
      btn.disabled = true;
      btn.textContent = "Uploading & Processing...";
      status.textContent = "Extracting clinical values with AI...";

      var targetPatientId = isDoctor ? document.getElementById("patientSelect").value : currentPatientId;
      if (!targetPatientId) {
        CA.setAlert("pageAlert", "Please select a patient.", "error");
        btn.disabled = false;
        btn.textContent = "Upload & Analyze Report";
        status.textContent = "";
        return;
      }

      var formData = new FormData();
      formData.append("patient_id", targetPatientId);
      formData.append("title", document.getElementById("title").value);
      formData.append("report_type", document.getElementById("reportType").value);
      formData.append("report_date", document.getElementById("reportDate").value);
      formData.append("notes", document.getElementById("notes").value);

      var fileInput = document.getElementById("reportFile");
      if (fileInput.files.length > 0) {
        formData.append("file", fileInput.files[0]);
      }

      try {
        var uploadResult = await CA.apiUpload("/reports", formData);
        var data = uploadResult.data || {};

        if (uploadResult.ok && data.success) {
          CA.showToast(data.message || "Report uploaded and processed!");
          form.reset();
          if (dateEl) dateEl.value = new Date().toISOString().split("T")[0];
          status.textContent = "Complete!";
          loadReports();
        } else {
          CA.setAlert("pageAlert", data.message || "Failed to upload report.", "error");
          status.textContent = "";
        }
      } catch (err) {
        CA.setAlert("pageAlert", "Network error during upload.", "error");
        status.textContent = "";
      }

      btn.disabled = false;
      btn.textContent = "Upload & Analyze Report";
    });
  }

  // Load Reports from Server
  async function loadReports(filterPid) {
    var pid = filterPid !== undefined ? filterPid : (isDoctor ? "" : currentPatientId);
    var endpoint = pid ? "/reports?patient_id=" + encodeURIComponent(pid) : "/reports";
    var res = await CA.apiRequest("GET", endpoint);
    var tableEl = document.getElementById("reportsTable");

    if (!res.data.success) {
      tableEl.innerHTML = '<p class="empty text-danger">Failed to load reports.</p>';
      return;
    }
    var reports = res.data.reports || [];
    if (reports.length === 0) {
      tableEl.innerHTML = '<p class="empty">No reports found.' + (isDoctor ? ' Patients have not uploaded any reports yet.' : ' Upload your first medical report using the form above.') + '</p>';
      return;
    }

    tableEl.innerHTML = "<table><thead><tr>" +
      "<th>Date</th>" +
      (isDoctor ? "<th>Patient</th>" : "<th>Consulting Doctor</th>") +
      "<th>Report Title</th>" +
      "<th>Type</th>" +
      "<th>Extracted Clinical Data</th>" +
      "<th>Notes</th>" +
      "<th>Actions</th>" +
      "</tr></thead><tbody>" +
      reports.map(function (r) {
        var ext = r.extracted_values || {};
        var extHtml = "";
        if (ext && Object.keys(ext).length > 0) {
          extHtml = "<div style='display:flex;flex-direction:column;gap:0.2rem'>";
          if (ext.bloodPressure) extHtml += "<span class='badge' style='background:#e8f4fd;color:#0b5cab'>BP: " + CA.escapeHtml(ext.bloodPressure) + "</span>";
          if (ext.cholesterol) extHtml += "<span class='badge' style='background:#fef3e6;color:#9b5506'>Chol: " + CA.escapeHtml(ext.cholesterol) + "</span>";
          if (ext.bloodSugar) extHtml += "<span class='badge' style='background:#eef8f1;color:#1c6c39'>Glucose: " + CA.escapeHtml(ext.bloodSugar) + "</span>";
          if (ext.heartRate) extHtml += "<span class='badge' style='background:#fdeef2;color:#b0122a'>HR: " + CA.escapeHtml(ext.heartRate) + " bpm</span>";
          extHtml += "</div>";
        } else {
          extHtml = "<span class='muted small'>No values extracted</span>";
        }

        var viewLink = r.has_file && r.stored_filename
          ? '<button type="button" class="btn btn-secondary small" style="padding:0.3rem 0.6rem" onclick="CA.viewReportFile(\'' + CA.escapeHtml(r.stored_filename) + '\')">📄 View</button>'
          : '<span class="muted small">—</span>';

        var assessLink = '<a href="new-assessment.html' + (isDoctor ? '?patientId=' + encodeURIComponent(r.patient_id) : '') + '" class="btn btn-ghost small" style="padding:0.3rem 0.5rem" title="Use in assessment">🩺 Assess</a>';

        var deleteBtn = '<button type="button" class="btn btn-ghost small" style="color:#b0122a;padding:0.3rem 0.4rem" onclick="deleteReport(\'' + r.id + '\')">✕</button>';

        var recipientCol = isDoctor
          ? "<td><strong>" + CA.escapeHtml(r.patient_name || CA.shortId(r.patient_id)) + "</strong><br><span class='muted small'>" + CA.shortId(r.patient_id) + "</span></td>"
          : "<td>" + (r.doctor_name ? "<span class='badge' style='background:#e8f4fd;color:#0b5cab'>👨‍⚕️ " + CA.escapeHtml(r.doctor_name) + "</span>" : "<span class='badge' style='background:#f5f5f5;color:#666'>Clinical Team</span>") + "</td>";

        return "<tr>" +
          "<td>" + CA.formatDate(r.report_date) + "</td>" +
          recipientCol +
          "<td><strong>" + CA.escapeHtml(r.title) + "</strong>" + (r.filename ? "<br><span class='muted small'>" + CA.escapeHtml(r.filename) + "</span>" : "") + "</td>" +
          "<td><span class='badge badge-soft'>" + CA.escapeHtml(r.report_type) + "</span></td>" +
          "<td>" + extHtml + "</td>" +
          "<td>" + CA.escapeHtml(r.notes || "—") + "</td>" +
          "<td><div style='display:flex;align-items:center;gap:0.4rem'>" + viewLink + assessLink + deleteBtn + "</div></td>" +
          "</tr>";
      }).join("") + "</tbody></table>";
  }

  window.deleteReport = async function(reportId) {
    if (!confirm("Are you sure you want to delete this report?")) return;
    try {
      var delRes = await CA.apiRequest("DELETE", "/reports/" + reportId);
      if (delRes.data.success) {
        CA.showToast("Report deleted.");
        loadReports();
      } else {
        CA.setAlert("pageAlert", delRes.data.message || "Failed to delete report.", "error");
      }
    } catch (err) {
      CA.setAlert("pageAlert", "Error deleting report.", "error");
    }
  };

  loadReports();
});
