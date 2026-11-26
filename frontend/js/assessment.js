document.addEventListener("DOMContentLoaded", async function () {
  var session = CA.getSession();
  if (session.role !== "doctor" && session.role !== "patient") {
    location.href = "login.html";
    return;
  }

  var params = new URLSearchParams(location.search);
  var patientId =
    params.get("patientId") || (session.role === "patient" && session.patient && (session.patient.id || session.patient._id));

  CA.renderShell({
    role: session.role,
    active: "assessment",
    content:
      '<div class="page-header"><div><h1>Cardiovascular Risk Assessment</h1><p class="muted">Enter clinical vitals and lifestyle metrics. The XGBoost ML model evaluates risk probability, and SHAP explains key drivers.</p></div></div>' +
      '<div id="pageAlert"></div>' +
      '<div id="reportCrosscheck" style="display:none;margin-bottom:1.5rem"></div>' +
      '<form class="card" id="assessForm">' +
      (session.role === "doctor"
        ? '<div class="field full"><label for="patientId">Patient ID</label><div style="display:flex;gap:0.5rem"><input id="patientId" name="patient_id" required placeholder="Enter or select patient ID" value="' +
          CA.escapeHtml(patientId || "") +
          '"><select id="patientSelectHelper" style="max-width:280px"><option value="">-- Quick select patient --</option></select></div></div>'
        : '<input type="hidden" name="patient_id" value="' + CA.escapeHtml(patientId || "") + '">') +
      '<div class="form-grid">' +
      field("age", "Age (years)", "number", "45") +
      select("gender", "Gender", ["Female", "Male"]) +
      field("height", "Height (cm)", "number", "165") +
      field("weight", "Weight (kg)", "number", "70") +
      field("bloodPressure", "Blood pressure (SYS/DIA)", "text", "120/80") +
      field("heartRate", "Heart rate (bpm)", "number", "72") +
      select("cholesterol", "Cholesterol Level", ["Normal", "Borderline", "High"]) +
      select("bloodSugar", "Blood Sugar / Glucose", ["Normal", "Borderline", "High"]) +
      select("smoking", "Smoking", ["No", "Yes", "Former"]) +
      select("alcohol", "Alcohol Consumption", ["No", "Yes"]) +
      select("physicalActivity", "Physical Activity", ["Low", "Moderate", "High"]) +
      select("familyHistory", "Family history of heart disease", ["No", "Yes"]) +
      "</div>" +
      '<h3 style="margin-top:1.25rem">Reported Symptoms & Concerns</h3><p class="muted small">Clinical symptom flags are analyzed separately from the ML prediction.</p>' +
      '<div class="checks">' +
      check("chestDiscomfort", "Chest discomfort / Angina") +
      check("shortnessOfBreath", "Shortness of breath (Dyspnea)") +
      check("exerciseSymptoms", "Exercise-related fatigue/pain") +
      check("fatigue", "Persistent unexplained fatigue") +
      check("dizziness", "Dizziness or fainting (Syncope)") +
      check("palpitations", "Heart palpitations / Irregular heartbeat") +
      "</div>" +
      '<div style="margin-top:1.5rem"><button class="btn btn-primary" type="submit" id="submitAssessBtn">Run Risk Assessment</button></div>' +
      "</form>" +
      CA.disclaimerHtml()
  });

  if (session.role === "patient" && !patientId) {
    CA.setAlert("pageAlert", "No patient ID found in session. Please sign in again.", "error");
  }

  // Doctor helper dropdown
  if (session.role === "doctor") {
    try {
      var patRes = await CA.apiRequest("GET", "/doctor/patients");
      if (patRes.data.success && patRes.data.patients) {
        var helperSelect = document.getElementById("patientSelectHelper");
        var idInput = document.getElementById("patientId");
        patRes.data.patients.forEach(function(p) {
          var opt = document.createElement("option");
          opt.value = p.id;
          opt.textContent = p.name + " (" + CA.shortId(p.id) + ")";
          if (p.id === patientId) opt.selected = true;
          helperSelect.appendChild(opt);
        });

        helperSelect.addEventListener("change", function() {
          if (this.value) {
            idInput.value = this.value;
            checkReportsForPatient(this.value);
          }
        });

        idInput.addEventListener("change", function() {
          if (this.value) checkReportsForPatient(this.value.trim());
        });
      }
    } catch (e) {
      console.warn("Could not populate doctor patient dropdown helper:", e);
    }
  }

  // Fetch recent reports to check for extracted values
  if (patientId) {
    checkReportsForPatient(patientId);
  }

  async function checkReportsForPatient(pid) {
    if (!pid) return;
    try {
      var reportsRes = await CA.apiRequest("GET", "/reports?patient_id=" + encodeURIComponent(pid));
      if (reportsRes.data.success && reportsRes.data.reports && reportsRes.data.reports.length > 0) {
        var latest = reportsRes.data.reports[0];
        if (latest.extracted_values && Object.keys(latest.extracted_values).length > 0) {
          renderCrosscheckPanel(latest);
        } else {
          document.getElementById("reportCrosscheck").style.display = "none";
        }
      } else {
        document.getElementById("reportCrosscheck").style.display = "none";
      }
    } catch(e) {
      console.warn("Failed to fetch reports for cross-check:", e);
    }
  }

  function renderCrosscheckPanel(report) {
    var ext = report.extracted_values;
    var container = document.getElementById("reportCrosscheck");
    
    var html = '<div class="card" style="border:1.5px solid var(--crimson);background:#fff9fa;box-shadow:var(--shadow)">' +
      '<div style="display:flex;justify-content:space-between;align-items:flex-start;flex-wrap:wrap;gap:0.5rem;margin-bottom:0.5rem">' +
        '<div>' +
          '<h2 style="color:var(--crimson);margin:0;font-size:1.15rem">📄 Latest Medical Report Detected</h2>' +
          '<p class="small muted" style="margin:0.2rem 0 0">Extracted from <strong>' + CA.escapeHtml(report.title) + '</strong> (' + CA.formatDate(report.report_date) + '). Please cross-check against the inputs below before assessment.</p>' +
        '</div>' +
        '<span class="badge" style="background:#e8f4fd;color:#0b5cab">OCR / AI Extracted</span>' +
      '</div>' +
      '<div class="grid grid-4" style="margin:0.8rem 0">';
      
    if (ext.bloodPressure) html += '<article class="stat-card" style="padding:0.75rem;background:#fff"><div class="label">Blood Pressure</div><div class="value" style="font-size:1.3rem;color:var(--crimson)">' + CA.escapeHtml(ext.bloodPressure) + '</div></article>';
    if (ext.cholesterol) html += '<article class="stat-card" style="padding:0.75rem;background:#fff"><div class="label">Cholesterol</div><div class="value" style="font-size:1.3rem;color:#9b5506">' + CA.escapeHtml(ext.cholesterol) + '</div></article>';
    if (ext.bloodSugar) html += '<article class="stat-card" style="padding:0.75rem;background:#fff"><div class="label">Blood Sugar</div><div class="value" style="font-size:1.3rem;color:#1c6c39">' + CA.escapeHtml(ext.bloodSugar) + '</div></article>';
    if (ext.heartRate) html += '<article class="stat-card" style="padding:0.75rem;background:#fff"><div class="label">Heart Rate</div><div class="value" style="font-size:1.3rem;color:#b0122a">' + CA.escapeHtml(ext.heartRate) + ' bpm</div></article>';
    
    html += '</div>' +
      '<div style="display:flex;gap:0.75rem;align-items:center;flex-wrap:wrap">' +
        '<button type="button" class="btn btn-secondary small" id="autofillBtn" style="font-weight:600">✓ Auto-fill Extracted Values into Form</button>' +
        (report.stored_filename ? '<button type="button" class="btn btn-ghost small" onclick="CA.viewReportFile(\'' + CA.escapeHtml(report.stored_filename) + '\')">View Original Document &rarr;</button>' : '') +
      '</div>' +
      '</div>';
      
    container.innerHTML = html;
    container.style.display = "block";
    
    document.getElementById("autofillBtn").addEventListener("click", function() {
      var form = document.getElementById("assessForm");
      if (ext.bloodPressure) form.bloodPressure.value = ext.bloodPressure;
      if (ext.cholesterol) form.cholesterol.value = ext.cholesterol;
      if (ext.bloodSugar) form.bloodSugar.value = ext.bloodSugar;
      if (ext.heartRate) form.heartRate.value = ext.heartRate;
      CA.showToast("Values filled from medical report! Please review before submitting.");
    });
  }

  document.getElementById("assessForm").addEventListener("submit", async function (event) {
    event.preventDefault();
    var form = event.target;
    var targetPid = (form.patient_id ? form.patient_id.value : "").trim();
    if (!targetPid) {
      CA.setAlert("pageAlert", "A patient ID is required to run and save this assessment.", "error");
      return;
    }

    var payload = {
      patient_id: targetPid,
      age: form.age.value,
      gender: form.gender.value,
      height: form.height.value,
      weight: form.weight.value,
      bloodPressure: form.bloodPressure.value.trim(),
      heartRate: form.heartRate.value,
      cholesterol: form.cholesterol.value,
      bloodSugar: form.bloodSugar.value,
      smoking: form.smoking.value,
      alcohol: form.alcohol.value,
      physicalActivity: form.physicalActivity.value,
      familyHistory: form.familyHistory.value,
      symptoms: {
        chestDiscomfort: form.chestDiscomfort.checked,
        shortnessOfBreath: form.shortnessOfBreath.checked,
        exerciseSymptoms: form.exerciseSymptoms.checked,
        fatigue: form.fatigue.checked,
        dizziness: form.dizziness.checked,
        palpitations: form.palpitations.checked
      }
    };

    var button = document.getElementById("submitAssessBtn");
    button.disabled = true;
    button.textContent = "Running ML Prediction...";

    try {
      var result = await CA.apiRequest("POST", "/assess", payload);
      if (!result.data.success) {
        CA.setAlert("pageAlert", result.data.message || "Assessment failed.", "error");
        button.disabled = false;
        button.textContent = "Run Risk Assessment";
        return;
      }
      var stored = Object.assign({}, result.data, { patient_id: payload.patient_id, inputs: payload });
      CA.saveLastAssessment(payload.patient_id, stored);
      location.href = "assessment-results.html?patientId=" + encodeURIComponent(payload.patient_id);
    } catch (err) {
      CA.setAlert("pageAlert", "Network or server error during assessment.", "error");
      button.disabled = false;
      button.textContent = "Run Risk Assessment";
    }
  });

  function field(name, label, type, placeholder) {
    return (
      '<div class="field"><label for="' +
      name +
      '">' +
      label +
      '</label><input id="' +
      name +
      '" name="' +
      name +
      '" type="' +
      type +
      '" ' +
      (placeholder ? 'placeholder="' + placeholder + '" ' : "") +
      "required></div>"
    );
  }

  function select(name, label, options) {
    return (
      '<div class="field"><label for="' +
      name +
      '">' +
      label +
      '</label><select id="' +
      name +
      '" name="' +
      name +
      '" required>' +
      options.map(function (opt) { return "<option>" + opt + "</option>"; }).join("") +
      "</select></div>"
    );
  }

  function check(name, label) {
    return '<label><input type="checkbox" name="' + name + '" id="' + name + '"> ' + label + "</label>";
  }
});
