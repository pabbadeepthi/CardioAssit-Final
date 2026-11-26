document.addEventListener("DOMContentLoaded", async function () {
  var session = CA.requireRole("patient");
  if (!session) return;
  var patient = session.patient || {};
  var patientId = patient.id || patient._id;
  var path = location.pathname.toLowerCase();

  if (/patient-profile\.html/.test(path)) {
    await renderProfile();
    return;
  }
  if (/patient-history\.html/.test(path)) {
    await renderHistory();
    return;
  }

  // Fetch real-time patient overview data from backend
  var overview = null;
  if (patientId) {
    try {
      var res = await CA.apiRequest("GET", "/patients/" + patientId + "/overview");
      if (res.data && res.data.success) {
        overview = res.data;
      }
    } catch (e) {
      console.warn("Could not load patient overview:", e);
    }
  }

  var latest = (overview && overview.latest_assessment) || CA.getLastAssessment(patientId);
  var score = latest && latest.riskScore != null ? latest.riskScore : (overview && overview.patient ? overview.patient.riskScore : patient.riskScore);
  var level = (latest && latest.riskLevel) || (overview && overview.patient ? overview.patient.riskLevel : patient.riskLevel);
  var shap = (latest && (latest.shap_factors || latest.shap)) || [];
  var concerns = (latest && latest.concerns) || [];
  var reports = (overview && overview.reports) || [];
  var followups = (overview && overview.followups) || [];
  var clinicalNotes = (overview && overview.patient && overview.patient.clinicalNotes) || patient.clinicalNotes || "";
  var hasResult = score != null && score !== "" && level && String(level).toUpperCase() !== "UNKNOWN";

  renderDashboard();

  function renderDashboard() {
    var reportsCount = reports.length;
    var followupsCount = followups.length;
    var assignedDoc = (overview && overview.assigned_doctor) || 
      (patient.doctor_name ? { id: patient.doctor_id, name: patient.doctor_name, specialty: patient.doctor_specialty, email: patient.doctor_email } : null);

    var reportsHtml = "";
    if (reports.length === 0) {
      reportsHtml = '<p class="empty" style="padding:1.5rem 1rem">No medical reports uploaded yet. Upload your first lab result or ECG below to share it with your doctor and get AI-assisted value extraction.</p>';
    } else {
      reportsHtml = '<div class="grid grid-2" style="margin-top:1rem">' +
        reports.map(function(r) {
          var ext = r.extracted_values || {};
          var badgesHtml = "";
          if (ext.bloodPressure) badgesHtml += '<span class="badge" style="background:#e8f4fd;color:#0b5cab;margin-right:0.35rem">🩺 BP: ' + CA.escapeHtml(ext.bloodPressure) + '</span>';
          if (ext.cholesterol) badgesHtml += '<span class="badge" style="background:#fef3e6;color:#9b5506;margin-right:0.35rem">🧪 Chol: ' + CA.escapeHtml(ext.cholesterol) + '</span>';
          if (ext.bloodSugar) badgesHtml += '<span class="badge" style="background:#eef8f1;color:#1c6c39;margin-right:0.35rem">🩸 Glucose: ' + CA.escapeHtml(ext.bloodSugar) + '</span>';
          if (ext.heartRate) badgesHtml += '<span class="badge" style="background:#fdeef2;color:#b0122a;margin-right:0.35rem">💓 Pulse: ' + CA.escapeHtml(ext.heartRate) + ' bpm</span>';

          var fileBtn = r.has_file && r.stored_filename
            ? '<button type="button" class="btn btn-secondary small" style="padding:0.35rem 0.65rem" onclick="CA.viewReportFile(\'' + CA.escapeHtml(r.stored_filename) + '\')">📄 View File</button>'
            : '';

          var docPill = r.doctor_name ? ' &bull; <span style="color:#0b5cab;font-weight:600">✓ Sent to ' + CA.escapeHtml(r.doctor_name) + '</span>' : ' &bull; <span style="color:#1b5e20;font-weight:600">✓ Shared with Doctor</span>';

          return '<div class="stat-card" style="display:flex;flex-direction:column;justify-content:space-between;border:1px solid var(--line)">' +
            '<div>' +
              '<div style="display:flex;justify-content:space-between;align-items:flex-start;gap:0.5rem;margin-bottom:0.4rem">' +
                '<h3 style="margin:0;font-size:1.05rem;font-weight:700">' + CA.escapeHtml(r.title) + '</h3>' +
                '<span class="badge" style="background:var(--blush);color:var(--crimson)">' + CA.escapeHtml(r.report_type) + '</span>' +
              '</div>' +
              '<p class="small muted" style="margin-bottom:0.6rem">Date: ' + CA.formatDate(r.report_date) + docPill + '</p>' +
              (r.notes ? '<p class="small" style="margin-bottom:0.6rem;background:#fcfbf9;padding:0.4rem 0.6rem;border-radius:8px">' + CA.escapeHtml(r.notes) + '</p>' : '') +
              (badgesHtml ? '<div style="margin-top:0.4rem;display:flex;flex-wrap:wrap;gap:0.3rem">' + badgesHtml + '</div>' : '<p class="small muted" style="margin:0.2rem 0">No automated values extracted</p>') +
            '</div>' +
            '<div style="display:flex;gap:0.5rem;margin-top:1rem;padding-top:0.6rem;border-top:1px solid var(--line);align-items:center">' +
              fileBtn +
              '<a href="new-assessment.html" class="btn btn-ghost small" style="padding:0.35rem 0.5rem">Use in Assessment &rarr;</a>' +
            '</div>' +
          '</div>';
        }).join("") +
      '</div>';
    }

    var followupsHtml = "";
    if (followups.length > 0) {
      followupsHtml = '<section class="card" style="margin-top:1.25rem">' +
        '<div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:0.8rem;margin-bottom:0.75rem">' +
          '<div>' +
            '<h2 style="font-size:1.2rem;margin:0">📅 Upcoming Follow-up Appointments</h2>' +
            '<p class="muted small" style="margin:0.2rem 0 0">Scheduled clinical checkups with your consulting cardiologist.</p>' +
          '</div>' +
          '<span class="badge" style="background:#e8f4fd;color:#0b5cab">' + followups.length + ' Scheduled</span>' +
        '</div>' +
        '<div class="table-wrap"><table>' +
          '<thead><tr><th>Appointment Date</th><th>Consulting Cardiologist</th><th>Reason</th><th>Instructions</th><th>Status</th></tr></thead>' +
          '<tbody>' +
          followups.map(function(f) {
            return '<tr>' +
              '<td><strong>' + CA.formatDate(f.scheduled_date) + '</strong></td>' +
              '<td><strong>' + CA.escapeHtml(f.doctor_name || (assignedDoc ? assignedDoc.name : 'Cardiologist')) + '</strong></td>' +
              '<td>' + CA.escapeHtml(f.reason || 'Cardiovascular Follow-up') + '</td>' +
              '<td><span class="small muted">' + CA.escapeHtml(f.notes || 'None') + '</span></td>' +
              '<td><span class="badge" style="background:#ffe9d6;color:#9a4b16">Scheduled</span></td>' +
            '</tr>';
          }).join('') +
          '</tbody>' +
        '</table></div>' +
      '</section>';
    }

    CA.renderShell({
      role: "patient",
      active: "dashboard",
      content:
        '<div class="page-header">' +
          '<div>' +
            '<h1>Your heart-health summary</h1>' +
            '<p class="muted">Hello' + (patient.name ? ", " + CA.escapeHtml(patient.name.split(" ")[0]) : "") + '. Your clinical records and medical reports are synced with your consulting doctor.</p>' +
          '</div>' +
          '<div style="display:flex;gap:0.6rem">' +
            '<a class="btn btn-secondary" href="#uploadCard">Upload Medical Report</a>' +
            '<a class="btn btn-primary" href="new-assessment.html">New Assessment</a>' +
          '</div>' +
        '</div>' +
        '<div id="pageAlert"></div>' +

        // Key stats grid
        '<div class="grid grid-4">' +
          '<article class="stat-card highlight"><div class="label">Latest Risk Score</div><div class="value">' + (hasResult ? score + '%' : '—') + '</div><p class="small muted">Model prediction</p></article>' +
          '<article class="stat-card"><div class="label">Risk Category</div><div class="value" style="font-size:1.4rem;padding-top:0.2rem">' + (hasResult ? CA.riskBadge(level) : '<span class="badge badge-unknown">Pending</span>') + '</div><p class="small muted">Cardiovascular tier</p></article>' +
          '<article class="stat-card"><div class="label">Medical Reports</div><div class="value">' + reportsCount + '</div><p class="small muted" style="color:#1b5e20">✓ Shared with doctor</p></article>' +
          '<article class="stat-card"><div class="label">Upcoming Follow-ups</div><div class="value">' + followupsCount + '</div><p class="small muted">' + (followupsCount > 0 ? 'Appointment booked' : 'None scheduled') + '</p></article>' +
        '</div>' +

        // Consulting Doctor Section
        '<section class="card" style="margin-top:1.25rem;border-left:5px solid var(--crimson)">' +
          '<div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:1rem">' +
            '<div style="display:flex;align-items:center;gap:1rem">' +
              '<div style="width:48px;height:48px;border-radius:50%;background:var(--blush);display:flex;align-items:center;justify-content:center;font-size:1.5rem">👨‍⚕️</div>' +
              '<div>' +
                '<div style="display:flex;align-items:center;gap:0.5rem;flex-wrap:wrap">' +
                  '<h2 style="margin:0;font-size:1.2rem">' + (assignedDoc ? CA.escapeHtml(assignedDoc.name) : 'No Cardiologist Selected') + '</h2>' +
                  (assignedDoc 
                    ? '<span class="badge" style="background:#e8f4fd;color:#0b5cab">' + CA.escapeHtml(assignedDoc.specialty || 'Cardiologist') + '</span>' 
                    : '<span class="badge" style="background:#ffe9d6;color:#9a4b16">Action Recommended</span>') +
                '</div>' +
                '<p class="muted small" style="margin:0.2rem 0 0">' +
                  (assignedDoc 
                    ? 'Your consulting doctor has direct access to review your health records, lab reports, and provide clinical guidance.' 
                    : 'Select a doctor to supervise your cardiovascular care, review lab reports, and provide clinical recommendations.') +
                '</p>' +
              '</div>' +
            '</div>' +
            '<div>' +
              '<button type="button" class="btn ' + (assignedDoc ? 'btn-secondary' : 'btn-primary') + ' small" id="toggleDoctorPickerBtn">' +
                (assignedDoc ? 'Change Doctor' : '👨‍⚕️ Select Your Doctor') +
              '</button>' +
            '</div>' +
          '</div>' +
          // Doctor Picker Container
          '<div id="doctorPickerContainer" style="display:none;margin-top:1.25rem;padding-top:1.25rem;border-top:1px solid var(--line)">' +
            '<h3 style="font-size:1.05rem;margin-bottom:0.4rem">Select From Available Cardiologists</h3>' +
            '<p class="small muted" style="margin-bottom:0.9rem">Choose your preferred doctor to be assigned to your health profile:</p>' +
            '<div id="doctorCardsGrid" class="grid grid-3">Loading doctors list...</div>' +
          '</div>' +
        '</section>' +
        followupsHtml +

        // Medical Reports Section
        '<section class="card" style="margin-top:1.25rem">' +
          '<div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:0.8rem;margin-bottom:0.5rem">' +
            '<div>' +
              '<h2 style="font-size:1.25rem;margin:0">📄 Medical Reports & Lab Results</h2>' +
              '<p class="muted small" style="margin:0.2rem 0 0">Upload your PDF lab results or image scans. Extracted values will be displayed and shared with your doctor.</p>' +
            '</div>' +
            '<span class="badge" style="background:#e4f4ea;color:#1f6b3a">Live Cloud Sync</span>' +
          '</div>' +
          reportsHtml +
        '</section>' +

        // Upload Form Card
        '<section class="card" id="uploadCard" style="margin-top:1.25rem;border:2px dashed var(--line);background:#faf8f6">' +
          '<h2 style="font-size:1.15rem;margin-bottom:0.4rem">📤 Upload New Medical Report</h2>' +
          '<p class="muted small" style="margin-bottom:1rem">Accepted formats: <strong>PDF, JPG, PNG</strong>. Our system will automatically parse vital stats like Blood Pressure, Cholesterol, and Blood Sugar.</p>' +
          '<form id="patientReportForm">' +
            '<div class="form-grid">' +
              '<div class="field"><label for="docTitle">Report Title</label><input type="text" id="docTitle" placeholder="e.g. Apollo Hospital Blood Panel" required></div>' +
              '<div class="field"><label for="docType">Report Type</label><select id="docType"><option>Blood Test</option><option>ECG / ECHO</option><option>Lipid Profile</option><option>Imaging / X-Ray</option><option>General Health Checkup</option></select></div>' +
              '<div class="field"><label for="docDate">Date of Examination</label><input type="date" id="docDate" required></div>' +
              '<div class="field"><label for="docFile">Choose File (PDF/JPG/PNG)</label><input type="file" id="docFile" accept=".pdf,image/jpeg,image/png" required></div>' +
              '<div class="field full"><label for="docNotes">Notes or Physician Remarks (Optional)</label><textarea id="docNotes" placeholder="E.g. Fasting 12 hours before test, prescribed statins..."></textarea></div>' +
            '</div>' +
            '<div style="margin-top:1rem;display:flex;align-items:center;gap:1rem">' +
              '<button type="submit" class="btn btn-primary" id="patientUploadBtn">Upload & Process Report</button>' +
              '<span class="small muted" id="uploadStatusText"></span>' +
            '</div>' +
          '</form>' +
        '</section>' +

        // Lower Grid: SHAP + Doctor Clinical Notes
        '<div class="grid grid-2" style="margin-top:1.25rem">' +
          '<section class="card"><h2>What Contributed Most</h2><p class="muted small">SHAP factors from your latest risk evaluation.</p>' +
          (shap.length
            ? shap.map(function (item) {
                return '<div class="shap-row" style="margin-bottom:0.5rem"><div class="meta"><span><strong>' + CA.escapeHtml(item.factor) + '</strong></span><span>' + CA.escapeHtml(item.level || "") + '</span></div></div>';
              }).join("")
            : '<p class="muted">No evaluation factors to display yet.</p>') +
          '</section>' +

          '<section class="card"><h2>Doctor Notes & Reviews</h2><p class="muted small">Direct clinical observations from your healthcare team.</p>' +
          (clinicalNotes
            ? '<div style="background:var(--blush);padding:1rem;border-radius:12px;border:1px solid #f3c3c8"><p style="margin:0;font-weight:600;color:var(--charcoal)">' + CA.escapeHtml(clinicalNotes) + '</p></div>'
            : '<p class="muted">No doctor review notes recorded yet.</p>') +
          '</section>' +
        '</div>' +
        CA.disclaimerHtml()
    });

    // Set today's date in datepicker by default
    var todayInput = document.getElementById("docDate");
    if (todayInput) {
      todayInput.value = new Date().toISOString().split("T")[0];
    }

    // Attach Doctor Picker Toggle
    var pickerToggleBtn = document.getElementById("toggleDoctorPickerBtn");
    var pickerContainer = document.getElementById("doctorPickerContainer");
    if (pickerToggleBtn && pickerContainer) {
      pickerToggleBtn.addEventListener("click", function () {
        var isHidden = pickerContainer.style.display === "none";
        pickerContainer.style.display = isHidden ? "block" : "none";
        if (isHidden) {
          loadDoctorCards(assignedDoc ? assignedDoc.id : null);
        }
      });
    }

    // Attach Upload Handler
    var uploadForm = document.getElementById("patientReportForm");
    if (uploadForm) {
      uploadForm.addEventListener("submit", async function (e) {
        e.preventDefault();
        var btn = document.getElementById("patientUploadBtn");
        var statusText = document.getElementById("uploadStatusText");
        btn.disabled = true;
        btn.textContent = "Processing & Extracting...";
        statusText.textContent = "Analyzing medical document with AI...";

        var formData = new FormData();
        formData.append("patient_id", patientId);
        formData.append("title", document.getElementById("docTitle").value);
        formData.append("report_type", document.getElementById("docType").value);
        formData.append("report_date", document.getElementById("docDate").value);
        formData.append("notes", document.getElementById("docNotes").value);

        var fileInput = document.getElementById("docFile");
        if (fileInput.files.length > 0) {
          formData.append("file", fileInput.files[0]);
        }

        try {
          var uploadRes = await CA.apiUpload("/reports", formData);
          var data = uploadRes.data || {};

          if (uploadRes.ok && data.success) {
            CA.showToast("Report uploaded and shared with doctor!");
            uploadForm.reset();
            statusText.textContent = "Upload complete!";
            setTimeout(async function() {
              var newOverview = await CA.apiRequest("GET", "/patients/" + patientId + "/overview");
              if (newOverview.data && newOverview.data.success) {
                overview = newOverview.data;
                reports = overview.reports || [];
                followups = overview.followups || [];
                latest = overview.latest_assessment || latest;
                score = latest && latest.riskScore != null ? latest.riskScore : (overview.patient ? overview.patient.riskScore : patient.riskScore);
                level = (latest && latest.riskLevel) || (overview.patient ? overview.patient.riskLevel : patient.riskLevel);
                shap = (latest && (latest.shap_factors || latest.shap)) || [];
                concerns = (latest && latest.concerns) || [];
                clinicalNotes = (overview.patient && overview.patient.clinicalNotes) || patient.clinicalNotes || "";
                hasResult = score != null && score !== "" && level && String(level).toUpperCase() !== "UNKNOWN";
                renderDashboard();
              }
            }, 800);
          } else {
            CA.setAlert("pageAlert", data.message || "Failed to upload report.", "error");
            statusText.textContent = "";
          }
        } catch (err) {
          CA.setAlert("pageAlert", "Network error during report upload.", "error");
          statusText.textContent = "";
        }

        btn.disabled = false;
        btn.textContent = "Upload & Process Report";
      });
    }
  }

  // Load and render doctors grid
  async function loadDoctorCards(currentDocId) {
    var grid = document.getElementById("doctorCardsGrid");
    if (!grid) return;
    
    try {
      var res = await CA.apiRequest("GET", "/doctors");
      if (!res.data || !res.data.success || !res.data.doctors || res.data.doctors.length === 0) {
        grid.innerHTML = '<p class="muted">No doctors found in the directory.</p>';
        return;
      }
      
      grid.innerHTML = res.data.doctors.map(function(doc) {
        var isSelected = currentDocId && String(currentDocId) === String(doc.id);
        return '<div class="card" style="border:1px solid ' + (isSelected ? 'var(--crimson)' : 'var(--beige)') + ';background:' + (isSelected ? '#fffbfb' : '#fff') + ';display:flex;flex-direction:column;justify-content:space-between">' +
          '<div>' +
            '<div style="display:flex;justify-content:space-between;align-items:flex-start;margin-bottom:0.4rem">' +
              '<h4 style="margin:0;font-size:1.05rem">' + CA.escapeHtml(doc.name) + '</h4>' +
              (isSelected ? '<span class="badge" style="background:#e4f4ea;color:#1f6b3a">Current</span>' : '') +
            '</div>' +
            '<p class="small" style="color:var(--crimson);font-weight:600;margin-bottom:0.3rem">' + CA.escapeHtml(doc.specialty || 'Cardiologist') + '</p>' +
            '<p class="small muted" style="margin-bottom:0.8rem">' + CA.escapeHtml(doc.email) + '</p>' +
          '</div>' +
          '<div>' +
            (isSelected 
              ? '<button type="button" class="btn btn-secondary small btn-block" disabled>Selected</button>' 
              : '<button type="button" class="btn btn-primary small btn-block" onclick="selectDoctor(\'' + doc.id + '\')">Select This Doctor</button>') +
          '</div>' +
        '</div>';
      }).join('');
    } catch(err) {
      grid.innerHTML = '<p class="text-danger small">Failed to load doctors list.</p>';
    }
  }

  window.selectDoctor = async function(docId) {
    if (!patientId) {
      CA.setAlert("pageAlert", "Session patient ID missing.", "error");
      return;
    }
    try {
      var res = await CA.apiRequest("POST", "/patients/" + patientId + "/doctor", { doctor_id: docId });
      if (res.data && res.data.success) {
        CA.showToast(res.data.message || "Doctor selected successfully!");
        // Update local session
        if (patient) {
          patient.doctor_id = docId;
          if (res.data.doctor) {
            patient.doctor_name = res.data.doctor.name;
            patient.doctor_specialty = res.data.doctor.specialty;
            patient.doctor_email = res.data.doctor.email;
          }
          localStorage.setItem("ca_patient_data", JSON.stringify(patient));
        }
        // Refresh overview
        var newOverview = await CA.apiRequest("GET", "/patients/" + patientId + "/overview");
        if (newOverview.data && newOverview.data.success) {
          overview = newOverview.data;
          reports = overview.reports || [];
          followups = overview.followups || [];
        }
        renderDashboard();
      } else {
        CA.setAlert("pageAlert", res.data.message || "Could not select doctor.", "error");
      }
    } catch(err) {
      CA.setAlert("pageAlert", "Network error selecting doctor.", "error");
    }
  };

  async function renderProfile() {
    var assignedDoc = null;
    try {
      var res = await CA.apiRequest("GET", "/patients/" + patientId + "/overview");
      if (res.data && res.data.success && res.data.assigned_doctor) {
        assignedDoc = res.data.assigned_doctor;
      }
    } catch(e) {}

    var docDisplay = assignedDoc 
      ? (assignedDoc.name + " (" + (assignedDoc.specialty || "Cardiologist") + ")") 
      : (patient.doctor_name ? patient.doctor_name : "None selected");

    CA.renderShell({
      role: "patient",
      active: "profile",
      content:
        '<div class="page-header"><div><h1>Profile & Care Team</h1><p class="muted">Your personal details and assigned consulting cardiologist.</p></div></div>' +
        '<div id="pageAlert"></div>' +
        '<section class="card">' +
        row("Name", patient.name) +
        row("Email", patient.email) +
        row("Age", patient.age) +
        row("Gender", patient.gender) +
        row("Phone", patient.phone) +
        row("Patient ID", CA.shortId(patient.id || patient._id)) +
        row("Consulting Doctor", docDisplay) +
        '<div style="margin-top:1.2rem">' +
        '<button type="button" class="btn btn-secondary" id="profileChangeDoctorBtn">Change Consulting Doctor</button>' +
        '</div>' +
        '<div id="profileDoctorPicker" style="display:none;margin-top:1.5rem;padding-top:1rem;border-top:1px solid var(--line)">' +
        '<h3>Choose Your Cardiologist</h3>' +
        '<div id="profileDoctorGrid" class="grid grid-3" style="margin-top:0.8rem">Loading...</div>' +
        '</div>' +
        '</section>'
    });

    var pBtn = document.getElementById("profileChangeDoctorBtn");
    var pPicker = document.getElementById("profileDoctorPicker");
    if (pBtn && pPicker) {
      pBtn.addEventListener("click", async function() {
        var isHidden = pPicker.style.display === "none";
        pPicker.style.display = isHidden ? "block" : "none";
        if (isHidden) {
          var docsRes = await CA.apiRequest("GET", "/doctors");
          var grid = document.getElementById("profileDoctorGrid");
          if (docsRes.data && docsRes.data.success && docsRes.data.doctors) {
            grid.innerHTML = docsRes.data.doctors.map(function(d) {
              return '<div class="card" style="border:1px solid var(--beige)">' +
                '<h4>' + CA.escapeHtml(d.name) + '</h4>' +
                '<p class="small" style="color:var(--crimson)">' + CA.escapeHtml(d.specialty || 'Cardiologist') + '</p>' +
                '<p class="small muted">' + CA.escapeHtml(d.email) + '</p>' +
                '<button type="button" class="btn btn-primary small btn-block" style="margin-top:0.6rem" onclick="selectDoctorFromProfile(\'' + d.id + '\')">Select</button>' +
                '</div>';
            }).join('');
          }
        }
      });
    }

    window.selectDoctorFromProfile = async function(docId) {
      var res = await CA.apiRequest("POST", "/patients/" + patientId + "/doctor", { doctor_id: docId });
      if (res.data && res.data.success) {
        CA.showToast(res.data.message || "Doctor updated!");
        if (patient) {
          patient.doctor_id = docId;
          if (res.data.doctor) {
            patient.doctor_name = res.data.doctor.name;
          }
          localStorage.setItem("ca_patient_data", JSON.stringify(patient));
        }
        await renderProfile();
      }
    };
  }

  async function renderHistory() {
    var historyRes = await CA.apiRequest("GET", "/patients/" + patientId + "/history");
    var history = (historyRes.data && historyRes.data.success) ? historyRes.data.history || [] : [];
    
    var historyHtml = "";
    if (history.length) {
      historyHtml =
        '<table><thead><tr><th>Date</th><th>Risk Score</th><th>Category</th><th>Priority</th><th>Concerns</th></tr></thead><tbody>' +
        history.map(function (v) {
          return (
            '<tr><td>' +
            CA.formatDate(v.date) +
            '</td><td><strong>' +
            (v.riskScore == null ? '—' : v.riskScore + '%') +
            '</strong></td><td>' +
            CA.riskBadge(v.riskLevel) +
            '</td><td>' +
            CA.escapeHtml(v.priority || 'Normal') +
            '</td><td>' +
            ((v.concerns && v.concerns.length) ? CA.escapeHtml(v.concerns.join(', ')) : '<span class="muted">None</span>') +
            '</td></tr>'
          );
        }).join('') +
        '</tbody></table>';
    } else {
      historyHtml = '<p class="empty">No past assessments found in your record. Complete a new assessment to see historical trends.</p>';
    }

    CA.renderShell({
      role: "patient",
      active: "history",
      content:
        '<div class="page-header"><div><h1>Assessment history</h1><p class="muted">Complete record of your previous cardiovascular risk assessments.</p></div>' +
        '<a class="btn btn-primary" href="new-assessment.html">New Assessment</a></div>' +
        '<section class="card">' +
        historyHtml +
        '</section>' +
        CA.disclaimerHtml()
    });
  }

  function row(label, value) {
    return '<p><strong>' + label + ':</strong> ' + CA.escapeHtml(value == null || value === '' ? '—' : value) + '</p>';
  }
});
