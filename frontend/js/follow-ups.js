document.addEventListener("DOMContentLoaded", async function () {
  var session = CA.requireRole("doctor");
  if (!session) return;

  var currentDoctorId = session.doctorId;
  var currentDoctorName = session.doctorName;

  var urlParams = new URLSearchParams(location.search);
  var preselectedPatientId = urlParams.get("patientId") || "";

  CA.renderShell({
    role: "doctor",
    active: "followups",
    content:
      '<div class="page-header">' +
        '<div>' +
          '<h1>Patient Follow-ups & Care Appointments</h1>' +
          '<p class="muted">Schedule clinical checkups, track overdue cases, and mark completed interventions.</p>' +
        '</div>' +
      '</div>' +
      '<div id="pageAlert"></div>' +
      '<div class="grid grid-2">' +
        // Scheduling Card
        '<section class="card">' +
          '<h2>📅 Schedule New Follow-up</h2>' +
          '<form id="followupForm">' +
            '<div class="field"><label for="patientSelect">Patient</label><select id="patientSelect" required><option value="">-- Choose Patient --</option></select></div>' +
            '<div class="field"><label for="schedDate">Appointment Date</label><input type="date" id="schedDate" required></div>' +
            '<div class="field full"><label for="reason">Reason for Checkup</label><input type="text" id="reason" placeholder="e.g. BP Monitoring, Statin Review, Echo Follow-up" required></div>' +
            '<div class="field full"><label for="notes">Clinical Instructions / Notes</label><textarea id="notes" placeholder="e.g. Bring fasting lipid profile, check blood pressure twice daily..."></textarea></div>' +
            '<div style="margin-top:1.25rem"><button type="submit" class="btn btn-primary" id="scheduleBtn">Schedule Appointment</button></div>' +
          '</form>' +
        '</section>' +

        // Follow-ups List Card
        '<section class="card">' +
          '<div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:0.5rem;margin-bottom:0.75rem">' +
            '<h2 style="margin:0">Scheduled Follow-ups</h2>' +
            '<select id="statusFilter" style="font-size:0.85rem;padding:0.3rem 0.5rem">' +
              '<option value="">All Appointments</option>' +
              '<option value="Scheduled">Pending / Scheduled</option>' +
              '<option value="Completed">Completed</option>' +
            '</select>' +
          '</div>' +
          '<div class="table-wrap" id="followupsTable">Loading follow-ups...</div>' +
        '</section>' +
      '</div>' +
      CA.disclaimerHtml()
  });

  // Default date to 7 days ahead
  var defaultDate = new Date();
  defaultDate.setDate(defaultDate.getDate() + 7);
  var schedDateEl = document.getElementById("schedDate");
  if (schedDateEl) {
    schedDateEl.value = defaultDate.toISOString().split("T")[0];
  }

  // Load patients for dropdown
  var patientsRes = await CA.apiRequest("GET", "/doctor/patients");
  var select = document.getElementById("patientSelect");
  if (patientsRes.data.success && patientsRes.data.patients) {
    patientsRes.data.patients.forEach(function(p) {
      var opt = document.createElement("option");
      opt.value = p.id;
      opt.textContent = p.name + " (" + CA.shortId(p.id) + ")";
      if (preselectedPatientId && p.id === preselectedPatientId) {
        opt.selected = true;
      }
      select.appendChild(opt);
    });
  }

  var allFollowups = [];

  async function loadFollowups() {
    var res = await CA.apiRequest("GET", "/followups");
    var tableEl = document.getElementById("followupsTable");
    
    if (!res.data.success) {
      tableEl.innerHTML = '<p class="empty text-danger">Failed to load appointments.</p>';
      return;
    }
    allFollowups = res.data.followups || [];
    renderFollowupsTable();
  }

  function renderFollowupsTable() {
    var tableEl = document.getElementById("followupsTable");
    var filterVal = document.getElementById("statusFilter") ? document.getElementById("statusFilter").value : "";

    var filtered = allFollowups.filter(function(f) {
      if (!filterVal) return true;
      return String(f.status).toLowerCase() === filterVal.toLowerCase();
    });

    if (filtered.length === 0) {
      tableEl.innerHTML = '<p class="empty">No appointments found matching filter.</p>';
      return;
    }
    
    tableEl.innerHTML = "<table><thead><tr><th>Date</th><th>Patient</th><th>Reason</th><th>Status</th><th>Actions</th></tr></thead><tbody>" +
      filtered.map(function(f) {
        var isCompleted = String(f.status).toLowerCase() === 'completed';
        var statusBadge = isCompleted 
          ? '<span class="badge" style="background:#e4f4ea;color:#1f6b3a">✓ Completed</span>' 
          : '<span class="badge" style="background:#ffe9d6;color:#9a4b16">Scheduled</span>';

        var actionBtn = isCompleted 
          ? '<span class="muted small">Archived</span>' 
          : '<button class="btn btn-secondary small" style="padding:0.25rem 0.5rem" onclick="completeFollowup(\'' + f.id + '\')">Mark Done</button>';

        var deleteBtn = '<button class="btn btn-ghost small" style="color:#b0122a;padding:0.25rem 0.4rem" onclick="deleteFollowup(\'' + f.id + '\')" title="Remove appointment">✕</button>';
          
        return "<tr>" +
          "<td><strong>" + CA.formatDate(f.scheduled_date) + "</strong></td>" +
          "<td><strong>" + CA.escapeHtml(f.patient_name) + "</strong></td>" +
          "<td>" + CA.escapeHtml(f.reason) + (f.notes ? "<br><span class='small muted'>" + CA.escapeHtml(f.notes) + "</span>" : "") + "</td>" +
          "<td>" + statusBadge + "</td>" +
          "<td><div style='display:flex;align-items:center;gap:0.4rem'>" + actionBtn + deleteBtn + "</div></td>" +
          "</tr>";
      }).join("") + "</tbody></table>";
  }

  var filterSelect = document.getElementById("statusFilter");
  if (filterSelect) {
    filterSelect.addEventListener("change", renderFollowupsTable);
  }

  window.completeFollowup = async function(id) {
    var res = await CA.apiRequest("PATCH", "/followups/" + id, { status: "Completed" });
    if (res.data.success) {
      CA.showToast("Follow-up marked as completed");
      loadFollowups();
    } else {
      CA.setAlert("pageAlert", res.data.message || "Failed to update", "error");
    }
  };

  window.deleteFollowup = async function(id) {
    if (!confirm("Are you sure you want to remove this appointment?")) return;
    var res = await CA.apiRequest("DELETE", "/followups/" + id);
    if (res.data.success) {
      CA.showToast("Appointment removed");
      loadFollowups();
    } else {
      CA.setAlert("pageAlert", res.data.message || "Failed to remove", "error");
    }
  };

  document.getElementById("followupForm").addEventListener("submit", async function (e) {
    e.preventDefault();
    var btn = document.getElementById("scheduleBtn");
    btn.disabled = true;

    var payload = {
      patient_id: document.getElementById("patientSelect").value,
      scheduled_date: document.getElementById("schedDate").value,
      reason: document.getElementById("reason").value,
      notes: document.getElementById("notes").value,
      doctor_id: currentDoctorId,
      doctor_name: currentDoctorName
    };
    
    var res = await CA.apiRequest("POST", "/followups", payload);
    btn.disabled = false;

    if (res.data.success) {
      CA.showToast("Follow-up scheduled successfully!");
      document.getElementById("followupForm").reset();
      if (schedDateEl) schedDateEl.value = defaultDate.toISOString().split("T")[0];
      loadFollowups();
    } else {
      CA.setAlert("pageAlert", res.data.message || "Failed to schedule", "error");
    }
  });

  loadFollowups();
});
