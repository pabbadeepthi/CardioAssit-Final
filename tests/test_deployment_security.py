"""
CardioAssist Comprehensive Deployment Security & Verification Suite
Tests all 22 deployment, authentication, ML, storage, and authorization aspects
without hardcoded credentials or demo account assumptions.
"""

import sys
import os
import json
import urllib.request
import urllib.error
import datetime
import uuid
import jwt

# Add backend directory to sys.path so we can provision doctors directly
BACKEND_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "backend")
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from create_doctor import create_doctor

BASE_URL = "http://127.0.0.1:5005/api"
RESULTS = []

def record(test_num, description, passed, detail=""):
    status = "PASS" if passed else "FAIL"
    print(f"[{status}] Test {test_num:02d}: {description}")
    if detail:
        print(f"        Detail: {detail}")
    RESULTS.append((test_num, description, passed, detail))

def http_req(method, endpoint, data=None, token=None, headers=None, raw_body=None, content_type="application/json"):
    url = f"{BASE_URL}{endpoint}"
    req_headers = {}
    if content_type:
        req_headers["Content-Type"] = content_type
    if token:
        req_headers["Authorization"] = f"Bearer {token}"
    if headers:
        req_headers.update(headers)

    if raw_body is not None:
        payload = raw_body
    elif data is not None:
        payload = json.dumps(data).encode("utf-8")
    else:
        payload = None

    req = urllib.request.Request(url, data=payload, headers=req_headers, method=method)

    try:
        with urllib.request.urlopen(req) as resp:
            content_type_header = resp.headers.get("Content-Type", "")
            raw_data = resp.read()
            if "application/json" in content_type_header:
                body = raw_data.decode("utf-8", errors="replace")
                try:
                    res_data = json.loads(body)
                except Exception:
                    res_data = body
            else:
                res_data = raw_data
            return resp.status, res_data
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")
        try:
            res_data = json.loads(body)
        except Exception:
            res_data = body
        return e.code, res_data
    except Exception as e:
        return 0, str(e)

def build_multipart(fields, files):
    boundary = f"----WebKitFormBoundary{uuid.uuid4().hex}"
    lines = []
    for k, v in fields.items():
        lines.append(f"--{boundary}".encode("utf-8"))
        lines.append(f'Content-Disposition: form-data; name="{k}"'.encode("utf-8"))
        lines.append(b"")
        lines.append(str(v).encode("utf-8"))

    for field_name, (filename, content, mime) in files.items():
        lines.append(f"--{boundary}".encode("utf-8"))
        lines.append(f'Content-Disposition: form-data; name="{field_name}"; filename="{filename}"'.encode("utf-8"))
        lines.append(f"Content-Type: {mime}".encode("utf-8"))
        lines.append(b"")
        lines.append(content if isinstance(content, bytes) else content.encode("utf-8"))

    lines.append(f"--{boundary}--".encode("utf-8"))
    lines.append(b"")
    body = b"\r\n".join(lines)
    return body, f"multipart/form-data; boundary={boundary}"

def run_tests():
    print("=" * 76)
    print("CardioAssist - Comprehensive Dynamic 22-Aspect Verification Suite")
    print("=" * 76)

    # 1. Health endpoint public monitoring check (DB connected & ML loaded)
    status, res = http_req("GET", "/health")
    health_passed = (
        status == 200 
        and res.get("status") == "healthy"
        and res.get("database") == "connected"
        and res.get("ml_model") == "loaded"
    )
    record(1, "Health endpoint check (MongoDB connected, ML model loaded)", 
           health_passed, f"Status={status}, response={res}")

    # 2. Public patient registration & privilege escalation prevention
    test_id = uuid.uuid4().hex[:6]
    pat_email = f"test_pat_{test_id}@cardiotest.local"
    pat_password = f"PatPass_{uuid.uuid4().hex[:8]}!"

    reg_patient_data = {
        "name": "Dynamic Test Patient",
        "email": pat_email,
        "password": pat_password,
        "role": "patient",
        "age": 52,
        "gender": "Male",
        "phone": "+91 9999900001"
    }
    status_reg, res_reg = http_req("POST", "/register", reg_patient_data)
    patient_registered = status_reg in (200, 201) and res_reg.get("success") and "token" in res_reg
    patient_id = res_reg.get("patient", {}).get("id") or res_reg.get("patient", {}).get("_id")

    # Try privilege escalation to doctor via public registration
    escalate_data = {
        "name": "Dr. Hacker Escalate",
        "email": f"hacker_{test_id}@cardiotest.local",
        "password": pat_password,
        "role": "doctor"
    }
    status_esc, _ = http_req("POST", "/register", escalate_data)
    escalate_blocked = status_esc == 403

    record(2, "Public registration allows patients only, blocks doctor creation (403)", 
           patient_registered and escalate_blocked,
           f"Patient reg={status_reg}, Doctor escalate={status_esc} (blocked)")

    # 3. Patient login & JWT generation
    status_login, res_login = http_req("POST", "/login", {"email": pat_email, "password": pat_password})
    patient_login_ok = status_login == 200 and res_login.get("success") and "token" in res_login and res_login.get("role") == "patient"
    patient_token = res_login.get("token")
    record(3, "Patient login & JWT generation", patient_login_ok, f"Status={status_login}, role={res_login.get('role')}")

    # 4. Dynamically provision Doctor 1 and Doctor 2 (no hardcoded demo accounts)
    doc1_email = f"doc_alpha_{test_id}@cardiotest.local"
    doc1_pass = f"DocPassA_{uuid.uuid4().hex[:8]}!"
    doc1_created = create_doctor("Dr. Alpha Specialist", doc1_email, doc1_pass, "Interventional Cardiology")

    doc2_email = f"doc_beta_{test_id}@cardiotest.local"
    doc2_pass = f"DocPassB_{uuid.uuid4().hex[:8]}!"
    doc2_created = create_doctor("Dr. Beta Specialist", doc2_email, doc2_pass, "Electrophysiology")

    status_d1, res_d1 = http_req("POST", "/login", {"email": doc1_email, "password": doc1_pass})
    doc1_ok = status_d1 == 200 and res_d1.get("success") and res_d1.get("role") == "doctor"
    doc1_token = res_d1.get("token")
    doc1_id = res_d1.get("doctor", {}).get("id")

    status_d2, res_d2 = http_req("POST", "/login", {"email": doc2_email, "password": doc2_pass})
    doc2_ok = status_d2 == 200 and res_d2.get("success") and res_d2.get("role") == "doctor"
    doc2_token = res_d2.get("token")
    doc2_id = res_d2.get("doctor", {}).get("id")

    record(4, "Dynamic doctor account provisioning & doctor JWT login", 
           doc1_created and doc2_created and doc1_ok and doc2_ok,
           f"Doc1={doc1_email} (login={status_d1}), Doc2={doc2_email} (login={status_d2})")

    # 5. Invalid password handling (401)
    status_inv, _ = http_req("POST", "/login", {"email": pat_email, "password": "DefinitelyWrongPassword123"})
    record(5, "Invalid password rejected with 401 Unauthorized", status_inv == 401, f"Status={status_inv}")

    # 6. Missing token rejection on protected routes (401)
    status_no_tok, _ = http_req("GET", "/doctor/patients")
    record(6, "Missing token rejected with 401 Unauthorized", status_no_tok == 401, f"Status={status_no_tok}")

    # 7. Invalid/tampered token rejection (401)
    status_tamper, _ = http_req("GET", "/doctor/patients", token="eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.tampered.token")
    record(7, "Invalid/tampered token rejected with 401 Unauthorized", status_tamper == 401, f"Status={status_tamper}")

    # 8. Expired token rejection (401)
    now_utc = datetime.datetime.now(datetime.timezone.utc)
    expired_payload = {
        "jti": str(uuid.uuid4()),
        "sub": str(patient_id),
        "role": "patient",
        "iat": now_utc - datetime.timedelta(hours=48),
        "exp": now_utc - datetime.timedelta(hours=24)
    }
    from utils.auth_middleware import get_jwt_secret
    expired_token = jwt.encode(expired_payload, get_jwt_secret(), algorithm="HS256")
    status_exp, _ = http_req("GET", f"/patients/{patient_id}/overview", token=expired_token)
    record(8, "Expired token rejected with 401 Unauthorized", status_exp == 401, f"Status={status_exp}")

    # 9. Token revocation on logout
    _, temp_login_res = http_req("POST", "/login", {"email": pat_email, "password": pat_password})
    temp_token = temp_login_res.get("token")
    status_logout, res_logout = http_req("POST", "/logout", token=temp_token)
    status_post_logout, res_post = http_req("GET", f"/patients/{patient_id}/overview", token=temp_token)
    revocation_passed = (
        status_logout == 200 
        and res_logout.get("success") 
        and status_post_logout == 401 
        and "revoked" in str(res_post).lower()
    )
    record(9, "Server-side token revocation on logout (subsequent request returns 401)", 
           revocation_passed,
           f"Logout status={status_logout}, Post-logout access={status_post_logout}")

    # 10. Patient cannot access another patient's records (403)
    status_cross_pat, _ = http_req("GET", "/patients/unauthorized-other-patient-uuid/overview", token=patient_token)
    record(10, "Patient cannot access another patient's records (403 Forbidden)", 
           status_cross_pat == 403, f"Status={status_cross_pat}")

    # 11. Patient cannot access doctor-only endpoints (403)
    status_pat_doc, _ = http_req("GET", "/doctor/patients", token=patient_token)
    record(11, "Patient cannot access doctor-only endpoints (403 Forbidden)", 
           status_pat_doc == 403, f"Status={status_pat_doc}")

    # 12. Doctor cannot access unassigned patient (403)
    status_unassigned_doc, _ = http_req("GET", f"/doctor/patients/{patient_id}", token=doc1_token)
    record(12, "Doctor cannot access unassigned patient (403 Forbidden)", 
           status_unassigned_doc == 403, f"Status={status_unassigned_doc}")

    # 13. Assign patient to Doctor 1, then test doctor-patient workflows
    status_assign, _ = http_req("POST", f"/patients/{patient_id}/doctor", {"doctor_id": doc1_id}, token=patient_token)
    status_doc1_pat, _ = http_req("GET", f"/doctor/patients/{patient_id}", token=doc1_token)
    record(13, "Patient chooses consulting doctor; assigned doctor gains clinical access", 
           status_assign == 200 and status_doc1_pat == 200, 
           f"Assign status={status_assign}, Doc1 access={status_doc1_pat}")

    # 14. ML assessment prediction with XGBoost (accuracy, features, scores preserved)
    assess_data = {
        "patient_id": patient_id,
        "age": 55,
        "gender": "male",
        "height": 172,
        "weight": 84,
        "bloodPressure": "145/92",
        "cholesterol": "High (>240)",
        "bloodSugar": "Normal (<100)",
        "smoking": "yes",
        "alcohol": "no",
        "physicalActivity": "sedentary",
        "symptoms": {"chestPain": True, "shortnessOfBreath": True}
    }
    status_assess, assess_res = http_req("POST", "/assess", assess_data, token=patient_token)
    ml_passed = (
        status_assess == 200
        and assess_res.get("success")
        and "riskScore" in assess_res
        and assess_res.get("riskLevel") in ("High", "Moderate", "Low")
    )
    record(14, "XGBoost cardiovascular risk prediction preserved", ml_passed,
           f"Score={assess_res.get('riskScore')}, Level={assess_res.get('riskLevel')}")

    # 15. SHAP explanations preserved (TreeExplainer contributions)
    shap_factors = assess_res.get("factors", [])
    shap_passed = len(shap_factors) > 0 and all("feature" in f and "contribution" in f for f in shap_factors)
    record(15, "SHAP TreeExplainer feature importance preserved", shap_passed,
           f"Extracted {len(shap_factors)} SHAP factor explanations")

    # 16. Report upload, Bearer file download, and query param token rejection
    rep_data = {
        "patient_id": patient_id,
        "title": "Clinical Lipid Profile Evaluation",
        "report_type": "Lipid Profile",
        "report_date": "2026-11-14",
        "notes": "Total Cholesterol: 240 mg/dL, Fasting Blood Sugar: 110 mg/dL, BP: 140/90 mmHg"
    }
    status_rep, rep_res = http_req("POST", "/reports", rep_data, token=patient_token)
    rep_id = rep_res.get("report_id")

    # Query param token rejection on file route
    status_query_token, _ = http_req("GET", f"/reports/file/sample_report.pdf?token={patient_token}")
    query_param_rejected = status_query_token == 401

    record(16, "Report created; URL query parameter token strictly rejected (401)", 
           status_rep == 200 and query_param_rejected,
           f"Report upload={status_rep}, Query param token access={status_query_token} (rejected)")

    # 17. Follow-up scheduling with current doctor
    followup_data = {
        "patient_id": patient_id,
        "doctor_id": doc1_id,
        "scheduled_date": (now_utc + datetime.timedelta(days=7)).isoformat(),
        "reason": "Cardiovascular post-assessment consultation",
        "notes": "Follow up on elevated BP and high cholesterol"
    }
    status_fol, fol_res = http_req("POST", "/followups", followup_data, token=patient_token)
    fol_id = fol_res.get("followup", {}).get("id")
    record(17, "Follow-up appointment scheduled with current doctor", 
           status_fol == 200 and fol_res.get("success"), f"Followup ID={fol_id}")

    # 18. Critical Check: Doctor Reassignment & Previous Doctor Access Revocation
    # Patient now switches from Doctor 1 to Doctor 2
    status_reassign, _ = http_req("POST", f"/patients/{patient_id}/doctor", {"doctor_id": doc2_id}, token=patient_token)

    # Previous Doctor 1 MUST LOSE ACCESS to:
    status_d1_details, _ = http_req("GET", f"/doctor/patients/{patient_id}", token=doc1_token)
    status_d1_reps, _ = http_req("GET", f"/reports?patient_id={patient_id}", token=doc1_token)
    status_d1_fol, _ = http_req("GET", f"/followups?patient_id={patient_id}", token=doc1_token)
    status_d1_rev, _ = http_req("POST", "/doctor/review", {"patientId": patient_id, "status": "Reviewed", "notes": "Hacked review"}, token=doc1_token)

    # New Doctor 2 MUST GAIN ACCESS to:
    status_d2_details, _ = http_req("GET", f"/doctor/patients/{patient_id}", token=doc2_token)
    status_d2_reps, res_d2_reps = http_req("GET", f"/reports?patient_id={patient_id}", token=doc2_token)

    prev_doc_lost_access = (
        status_d1_details == 403 
        and status_d1_reps == 403 
        and status_d1_fol == 403 
        and status_d1_rev == 403
    )
    new_doc_gained_access = (
        status_d2_details == 200 
        and status_d2_reps == 200 
        and len(res_d2_reps.get("reports", [])) >= 1
    )

    reassignment_security_passed = status_reassign == 200 and prev_doc_lost_access and new_doc_gained_access
    record(18, "Doctor reassignment: Previous doctor immediately loses all access (403); new doctor gains access",
           reassignment_security_passed,
           f"Reassign={status_reassign}, Prev Doc blocked (details={status_d1_details}, reports={status_d1_reps}, followups={status_d1_fol}, review={status_d1_rev}), New Doc active={status_d2_details}")

    # 19. Security check: Seeding endpoint rejects admin key in URL query parameter
    status_seed_query, _ = http_req("POST", "/seed?admin_key=secretkey123")
    record(19, "Seeding endpoint rejects administrator keys in URL query parameters (400/403)", 
           status_seed_query in (400, 403), f"Status={status_seed_query}")

    # 20. Both dashboards operational with current clinical review workflow
    status_ov, res_ov = http_req("GET", f"/patients/{patient_id}/overview", token=patient_token)
    patient_dash_ok = status_ov == 200 and res_ov.get("success") and "patient" in res_ov

    review_data = {
        "patientId": patient_id,
        "status": "Reviewed",
        "notes": "Patient advised lifestyle modification, regular BP monitoring, and cardiology follow-up."
    }
    status_rev, res_rev = http_req("POST", "/doctor/review", review_data, token=doc2_token)
    review_ok = status_rev == 200 and res_rev.get("success")

    record(20, "Both dashboards operational with active clinical review workflow", 
           patient_dash_ok and review_ok,
           f"Patient dash={status_ov}, Current doctor review={status_rev}")

    # 21. Model analysis endpoint returns ML metrics comparison
    status_ma, res_ma = http_req("GET", "/model-analysis", token=patient_token)
    model_analysis_passed = (
        status_ma == 200
        and isinstance(res_ma, dict)
        and ("models" in res_ma or "metrics" in res_ma or "comparison" in res_ma or len(res_ma) > 0)
    )
    record(21, "ML model analysis comparison metrics retrieved for authenticated user",
           model_analysis_passed, f"Status={status_ma}, keys={list(res_ma.keys()) if isinstance(res_ma, dict) else 'non-dict'}")

    # 22. Storage abstraction & Bearer-authenticated report file streaming
    # Upload binary file using multipart/form-data
    sample_file_content = b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\nTest Medical Report Document Body"
    form_fields = {
        "patient_id": patient_id,
        "title": "Confidential Cardiac Echo Report",
        "report_type": "Echocardiogram",
        "report_date": "2026-11-26",
        "notes": "Ejection fraction: 55%, normal valves, no LVH"
    }
    form_files = {
        "file": ("cardiac_echo_test.pdf", sample_file_content, "application/pdf")
    }
    mp_body, mp_content_type = build_multipart(form_fields, form_files)
    status_file_up, res_file_up = http_req(
        "POST", "/reports", 
        raw_body=mp_body, 
        content_type=mp_content_type, 
        token=patient_token
    )
    file_upload_ok = status_file_up == 200 and res_file_up.get("success") and "file_url" in res_file_up
    stored_name = res_file_up.get("file_url", "").split("/")[-1] if file_upload_ok else ""

    # Fetch file as authorized patient using Bearer token
    status_fetch_pat, file_bytes_pat = http_req("GET", f"/reports/file/{stored_name}", token=patient_token, content_type=None)
    pat_file_ok = status_fetch_pat == 200 and file_bytes_pat == sample_file_content

    # Attempt fetch without token (Must be rejected 401)
    status_fetch_unauth, _ = http_req("GET", f"/reports/file/{stored_name}", content_type=None)
    unauth_file_rejected = status_fetch_unauth == 401

    # Attempt fetch by reassigned previous doctor (Doctor 1 must be rejected 403)
    status_fetch_d1, _ = http_req("GET", f"/reports/file/{stored_name}", token=doc1_token, content_type=None)
    prev_doc_file_rejected = status_fetch_d1 == 403

    # Fetch by current assigned doctor (Doctor 2 must succeed 200)
    status_fetch_d2, file_bytes_d2 = http_req("GET", f"/reports/file/{stored_name}", token=doc2_token, content_type=None)
    curr_doc_file_ok = status_fetch_d2 == 200 and file_bytes_d2 == sample_file_content

    storage_passed = (
        file_upload_ok 
        and pat_file_ok 
        and unauth_file_rejected 
        and prev_doc_file_rejected 
        and curr_doc_file_ok
    )
    record(22, "Storage abstraction & Bearer file streaming: authorized patient/doctor access verified, unauth (401) & prev doctor (403) blocked",
           storage_passed,
           f"Upload={status_file_up}, PatFetch={status_fetch_pat}, NoToken={status_fetch_unauth}, PrevDoc={status_fetch_d1}, CurrDoc={status_fetch_d2}")

    print("=" * 76)
    total_passed = sum(1 for _, _, p, _ in RESULTS if p)
    print(f"VERIFICATION SUMMARY: {total_passed}/{len(RESULTS)} tests PASSED")
    print("=" * 76)

    # Automatic test data teardown to ensure zero test records remain in the database
    cleanup_test_data(
        patient_id=patient_id,
        doctor_ids=[doc1_id, doc2_id],
        report_ids=[rep_id],
        stored_files=[stored_name]
    )

    return total_passed == len(RESULTS)

def cleanup_test_data(patient_id, doctor_ids, report_ids, stored_files):
    """Cleans up all test entities from the database and storage to ensure no artifacts remain."""
    print("\n--- Cleaning up test records from database and storage ---")
    try:
        from database.db import (
            get_users_collection, get_patients_collection,
            get_assessments_collection, get_followups_collection,
            get_reports_collection
        )
        from services.storage_service import get_storage
        
        users_col = get_users_collection()
        patients_col = get_patients_collection()
        assessments_col = get_assessments_collection()
        followups_col = get_followups_collection()
        reports_col = get_reports_collection()
        storage = get_storage()

        if patients_col is not None and patient_id:
            patients_col.delete_one({"_id": patient_id})
        if users_col is not None:
            if patient_id:
                users_col.delete_one({"_id": patient_id})
            for d_id in doctor_ids:
                if d_id:
                    users_col.delete_one({"_id": d_id})
        if assessments_col is not None and patient_id:
            assessments_col.delete_many({"patient_id": patient_id})
        if followups_col is not None and patient_id:
            followups_col.delete_many({"patient_id": patient_id})
        if reports_col is not None and patient_id:
            reports_col.delete_many({"patient_id": patient_id})
        for f in stored_files:
            if f and storage:
                storage.delete_file(f)
        print("[SUCCESS] All test records cleaned up successfully.")
    except Exception as e:
        print(f"Cleanup notice: {e}")

if __name__ == "__main__":
    success = run_tests()
    sys.exit(0 if success else 1)
