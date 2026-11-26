document.addEventListener("DOMContentLoaded", async function () {
  var loginForm = document.getElementById("loginForm");
  var registerForm = document.getElementById("registerForm");
  var params = new URLSearchParams(location.search);
  var requestedRole = params.get("role") || "patient";

  if (params.get("expired") === "1") {
    CA.setAlert("formAlert", "Your session has expired. Please sign in again.", "info");
  }

  var doctorTab = document.getElementById("tabDoctor");
  var patientTab = document.getElementById("tabPatient");
  if (doctorTab && patientTab) {
    setRole(requestedRole);
    doctorTab.addEventListener("click", function () {
      setRole("doctor");
    });
    patientTab.addEventListener("click", function () {
      setRole("patient");
    });
  }

  // Handle Login
  if (loginForm) {
    loginForm.addEventListener("submit", async function (event) {
      event.preventDefault();
      CA.setAlert("formAlert", "");
      var email = loginForm.email.value.trim();
      var password = loginForm.password.value;
      var button = loginForm.querySelector('button[type="submit"]');
      button.disabled = true;

      var result = await CA.apiRequest("POST", "/login", { email: email, password: password });
      button.disabled = false;
      if (!result.data.success) {
        CA.setAlert("formAlert", result.data.message || "Login failed.", "error");
        return;
      }
      
      // Store JWT token securely in localStorage
      if (result.data.token) {
        localStorage.setItem("ca_token", result.data.token);
      }

      if (result.data.doctor) {
        localStorage.setItem("ca_role", "doctor");
        localStorage.setItem("ca_doctor_id", result.data.doctor.id);
        localStorage.setItem("ca_doctor_email", result.data.doctor.email);
        localStorage.setItem("ca_doctor_name", result.data.doctor.name);
        location.href = "doctor-dashboard.html";
      } else {
        localStorage.setItem("ca_role", "patient");
        localStorage.setItem("ca_patient_data", JSON.stringify(result.data.patient));
        location.href = "patient-dashboard.html";
      }
    });
  }

  // Handle Registration (Patients Only)
  if (registerForm) {
    var docSelect = document.getElementById("doctorSelect");

    // Populate Doctors dropdown for patient selection
    try {
      var docsRes = await CA.apiRequest("GET", "/doctors");
      if (docsRes.data && docsRes.data.success && docsRes.data.doctors) {
        docsRes.data.doctors.forEach(function (doc) {
          var opt = document.createElement("option");
          opt.value = doc.id;
          opt.textContent = doc.name + " (" + (doc.specialty || "Cardiologist") + ")";
          if (docSelect) docSelect.appendChild(opt);
        });
      }
    } catch (e) {
      console.warn("Could not load doctors list for registration:", e);
    }

    registerForm.addEventListener("submit", async function (event) {
      event.preventDefault();
      CA.setAlert("formAlert", "");
      
      // Public registration is restricted to patients only
      var payload = {
        role: 'patient',
        name: registerForm.name.value.trim(),
        email: registerForm.email.value.trim(),
        password: registerForm.password.value,
        phone: registerForm.phone.value.trim(),
        age: registerForm.age.value,
        gender: registerForm.gender.value
      };

      if (docSelect && docSelect.value) {
        payload.doctor_id = docSelect.value;
      }

      if (payload.password !== registerForm.confirmPassword.value) {
        CA.setAlert("formAlert", "Passwords do not match.", "error");
        return;
      }
      if (payload.password.length < 6) {
        CA.setAlert("formAlert", "Password must be at least 6 characters.", "error");
        return;
      }

      var button = registerForm.querySelector('button[type="submit"]');
      button.disabled = true;
      var result = await CA.apiRequest("POST", "/register", payload);
      button.disabled = false;

      if (!result.data.success) {
        CA.setAlert("formAlert", result.data.message || "Registration failed.", "error");
        return;
      }

      // Store JWT token on successful registration
      if (result.data.token) {
        localStorage.setItem("ca_token", result.data.token);
      }
      
      localStorage.setItem("ca_role", "patient");
      localStorage.setItem("ca_patient_data", JSON.stringify(result.data.patient));
      location.href = "patient-dashboard.html";
    });
  }

  function setRole(role) {
    if (!loginForm) return;
    loginForm.role.value = role;
    doctorTab.classList.toggle("active", role === "doctor");
    patientTab.classList.toggle("active", role === "patient");
    var note = document.getElementById("roleNote");
    if (note) {
      note.style.display = "none";
    }
  }
});
