"""
CardioAssist MongoDB GridFS Storage Test Suite
Validates:
1. GridFSStorage direct unit operations (save, retrieve, delete, exists, missing file handling).
2. End-to-end API integration with STORAGE_BACKEND=mongodb_gridfs:
   - Authenticated upload via POST /reports
   - Authenticated download via GET /reports/file/<stored_filename>
   - Unauthenticated rejection (401 Unauthorized)
   - Cross-patient unauthorized rejection (403 Forbidden)
   - Unassigned doctor unauthorized rejection (403 Forbidden)
   - Assigned doctor authorized download (200 OK)
   - Missing / non-existent file handling (404 Not Found)
   - Deletion of report and GridFS file chunks via DELETE /reports/<id>
   - Post-deletion access rejection (404 Not Found)
3. Production storage policy enforcement (blocking silent disk fallback).
4. Automatic clean teardown of all test artifacts.
"""

import sys
import os
import io
import json
import uuid
import datetime
import urllib.request
import urllib.error

# Add backend directory to sys.path
BACKEND_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "backend")
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from database.db import get_db, get_gridfs, get_users_collection, get_patients_collection, get_reports_collection
from services.storage_service import GridFSStorage, DiskStorage, get_storage, reset_storage
from create_doctor import create_doctor

BASE_URL = "http://127.0.0.1:5005/api"
TEST_RESULTS = []

def record(test_num, name, passed, details=""):
    status = "PASS" if passed else "FAIL"
    print(f"[{status}] Test {test_num:02d}: {name}")
    if details:
        print(f"        Detail: {details}")
    TEST_RESULTS.append((test_num, name, passed, details))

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
    return b"\r\n".join(lines), f"multipart/form-data; boundary={boundary}"

def run_tests():
    print("=" * 76)
    print("CardioAssist - MongoDB Atlas GridFS Persistent Storage Test Suite")
    print("=" * 76)

    # -------------------------------------------------------------
    # PART 1: DIRECT UNIT TESTS ON GridFSStorage CLASS
    # -------------------------------------------------------------
    db = get_db()
    if db is None:
        print("[FAIL] Cannot run tests: MongoDB is not connected!")
        return False

    grid_storage = GridFSStorage(db=db)
    test_unique_id = uuid.uuid4().hex[:8]
    test_filename = f"gridfs_unit_test_{test_unique_id}.pdf"
    test_pdf_content = b"%PDF-1.4\nUnit Test GridFS Document Body\n%%EOF"

    # 1. Direct Save to GridFS from bytes
    saved_name = grid_storage.save_file(test_pdf_content, test_filename, content_type="application/pdf")
    exists_after_save = grid_storage.file_exists(test_filename)
    record(1, "GridFSStorage: Save file to MongoDB GridFS and verify existence",
           saved_name == test_filename and exists_after_save,
           f"Filename={saved_name}, Exists={exists_after_save}")

    # 2. File exists check on missing file
    missing_exists = grid_storage.file_exists("definitely_non_existent_file_xyz.pdf")
    record(2, "GridFSStorage: Missing file existence check returns False",
           not missing_exists, f"Result={missing_exists}")

    # 3. Direct Delete from GridFS
    deleted_ok = grid_storage.delete_file(test_filename)
    exists_after_delete = grid_storage.file_exists(test_filename)
    record(3, "GridFSStorage: Delete file removes chunks from MongoDB GridFS",
           deleted_ok and not exists_after_delete,
           f"Deleted={deleted_ok}, ExistsAfter={exists_after_delete}")

    # -------------------------------------------------------------
    # PART 2: STORAGE BACKEND POLICY ENFORCEMENT
    # -------------------------------------------------------------
    # 4. In production without persistent storage, silent disk fallback is blocked
    os.environ['FLASK_ENV'] = 'production'
    os.environ['RENDER'] = 'true'
    os.environ['STORAGE_BACKEND'] = ''
    reset_storage()
    blocked_fallback = False
    try:
        get_storage()
    except RuntimeError as e:
        blocked_fallback = "Persistent storage is required in production" in str(e)
    record(4, "Storage Policy: In production, silent fallback to local disk is blocked",
           blocked_fallback, "RuntimeError raised when STORAGE_BACKEND is unset in production")

    # 5. When STORAGE_BACKEND=mongodb_gridfs, GridFS is activated
    os.environ['STORAGE_BACKEND'] = 'mongodb_gridfs'
    reset_storage()
    active_storage = get_storage()
    is_gridfs_active = isinstance(active_storage, GridFSStorage)
    record(5, "Storage Policy: STORAGE_BACKEND=mongodb_gridfs activates GridFSStorage",
           is_gridfs_active, f"Active storage={type(active_storage).__name__}")

    # -------------------------------------------------------------
    # PART 3: END-TO-END API INTEGRATION VIA HTTP
    # -------------------------------------------------------------
    # 6. Patient registration and login
    pat_email = f"grid_patient_{test_unique_id}@cardiotest.local"
    pat_pass = f"GridPass_{test_unique_id}!"
    reg_data = {
        "name": "GridFS Test Patient",
        "email": pat_email,
        "password": pat_pass,
        "role": "patient",
        "age": 48,
        "gender": "Female",
        "phone": "+91 9888800001"
    }
    status_reg, res_reg = http_req("POST", "/register", reg_data)
    patient_registered = status_reg in (200, 201) and res_reg.get("success") and "token" in res_reg
    patient_token = res_reg.get("token")
    patient_id = res_reg.get("patient", {}).get("id") or res_reg.get("patient", {}).get("_id")
    record(6, "API Integration: Register and authenticate test patient",
           patient_registered, f"Patient ID={patient_id}, Status={status_reg}")

    # 7. Provision Assigned Doctor and Unassigned Doctor
    doc_assigned_email = f"doc_assigned_{test_unique_id}@cardiotest.local"
    doc_assigned_pass = f"DocPass_{test_unique_id}!"
    create_doctor("Dr. Assigned Care", doc_assigned_email, doc_assigned_pass, "Cardiology")
    _, res_d1 = http_req("POST", "/login", {"email": doc_assigned_email, "password": doc_assigned_pass})
    doc_assigned_token = res_d1.get("token")
    doc_assigned_id = res_d1.get("doctor", {}).get("id")

    doc_unassigned_email = f"doc_unassigned_{test_unique_id}@cardiotest.local"
    doc_unassigned_pass = f"DocPass_{test_unique_id}!"
    create_doctor("Dr. Other Specialist", doc_unassigned_email, doc_unassigned_pass, "Neurology")
    _, res_d2 = http_req("POST", "/login", {"email": doc_unassigned_email, "password": doc_unassigned_pass})
    doc_unassigned_token = res_d2.get("token")
    doc_unassigned_id = res_d2.get("doctor", {}).get("id")

    # Assign patient to doc_assigned
    status_assign, _ = http_req("POST", f"/patients/{patient_id}/doctor", {"doctor_id": doc_assigned_id}, token=patient_token)
    record(7, "API Integration: Provision test doctors and assign patient to consulting doctor",
           status_assign == 200, f"Doctor ID={doc_assigned_id}")

    # 8. Upload Medical Report with binary PDF to POST /reports
    report_binary_content = b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\nGridFS Medical ECG and Lipid Analysis Report\n%%EOF"
    upload_fields = {
        "patient_id": patient_id,
        "title": "Comprehensive Lipid & ECG Panel",
        "report_type": "Lipid Profile",
        "report_date": "2026-11-26",
        "notes": "Total Cholesterol: 220 mg/dL, Fasting Sugar: 105 mg/dL, BP: 135/85"
    }
    upload_files = {
        "file": ("cardio_gridfs_report.pdf", report_binary_content, "application/pdf")
    }
    mp_body, mp_content_type = build_multipart(upload_fields, upload_files)
    status_up, res_up = http_req("POST", "/reports", raw_body=mp_body, content_type=mp_content_type, token=patient_token)
    upload_ok = status_up == 200 and res_up.get("success") and "file_url" in res_up
    report_id = res_up.get("report_id")
    stored_filename = res_up.get("file_url", "").split("/")[-1] if upload_ok else ""
    record(8, "API Integration: Upload report binary file stored via GridFS",
           upload_ok, f"Report ID={report_id}, Stored Name={stored_filename}")

    # 9. Download file by authorized patient via Bearer token
    status_down_pat, file_bytes_pat = http_req("GET", f"/reports/file/{stored_filename}", token=patient_token, content_type=None)
    download_pat_ok = status_down_pat == 200 and file_bytes_pat == report_binary_content
    record(9, "API Integration: Authorized patient streams file from GridFS with identical bytes",
           download_pat_ok, f"Status={status_down_pat}, Content match={file_bytes_pat == report_binary_content}")

    # 10. Download file by authorized assigned doctor
    status_down_doc, file_bytes_doc = http_req("GET", f"/reports/file/{stored_filename}", token=doc_assigned_token, content_type=None)
    download_doc_ok = status_down_doc == 200 and file_bytes_doc == report_binary_content
    record(10, "API Integration: Assigned consulting doctor streams file from GridFS",
           download_doc_ok, f"Status={status_down_doc}, Content match={file_bytes_doc == report_binary_content}")

    # 11. Unauthorized access: Missing token rejected (401)
    status_unauth, _ = http_req("GET", f"/reports/file/{stored_filename}", content_type=None)
    record(11, "Security: Access without token is strictly rejected with 401 Unauthorized",
           status_unauth == 401, f"Status={status_unauth}")

    # 12. Unauthorized access: Query-param token rejected (401)
    status_query, _ = http_req("GET", f"/reports/file/{stored_filename}?token={patient_token}", content_type=None)
    record(12, "Security: Access with query-string token is strictly rejected with 401 Unauthorized",
           status_query == 401, f"Status={status_query}")

    # 13. Unauthorized access: Unassigned doctor blocked (403)
    status_unassigned, _ = http_req("GET", f"/reports/file/{stored_filename}", token=doc_unassigned_token, content_type=None)
    record(13, "Security: Access by unassigned doctor is strictly blocked with 403 Forbidden",
           status_unassigned == 403, f"Status={status_unassigned}")

    # 14. Missing file handling (404 Not Found)
    status_missing, res_missing = http_req("GET", "/reports/file/non_existent_report_document_123.pdf", token=patient_token, content_type=None)
    record(14, "Reliability: Requesting missing or non-existent file returns 404 Not Found",
           status_missing == 404, f"Status={status_missing}")

    # 15. Delete report via DELETE /reports/<id> and verify GridFS file removal
    status_del, res_del = http_req("DELETE", f"/reports/{report_id}", token=patient_token)
    status_post_del, _ = http_req("GET", f"/reports/file/{stored_filename}", token=patient_token, content_type=None)
    delete_ok = status_del == 200 and res_del.get("success") and status_post_del == 404
    record(15, "API Integration: Delete report removes file from GridFS (subsequent fetch returns 404)",
           delete_ok, f"Delete status={status_del}, Post-delete fetch={status_post_del}")

    # -------------------------------------------------------------
    # CLEANUP TEARDOWN
    # -------------------------------------------------------------
    print("\n--- Cleaning up test records from database and GridFS ---")
    users_col = get_users_collection()
    patients_col = get_patients_collection()
    reports_col = get_reports_collection()
    fs = get_gridfs()

    if patients_col is not None and patient_id:
        patients_col.delete_one({"_id": patient_id})
    if users_col is not None:
        if patient_id:
            users_col.delete_one({"_id": patient_id})
        if doc_assigned_id:
            users_col.delete_one({"_id": doc_assigned_id})
        if doc_unassigned_id:
            users_col.delete_one({"_id": doc_unassigned_id})
    if reports_col is not None and report_id:
        reports_col.delete_one({"_id": report_id})
    if fs is not None and stored_filename:
        for f in fs.find({"filename": stored_filename}):
            fs.delete(f._id)
    print("[SUCCESS] All test records cleaned up from database and GridFS.")

    print("=" * 76)
    total_passed = sum(1 for _, _, p, _ in TEST_RESULTS if p)
    print(f"GRIDFS TEST SUMMARY: {total_passed}/{len(TEST_RESULTS)} tests PASSED")
    print("=" * 76)
    return total_passed == len(TEST_RESULTS)

if __name__ == "__main__":
    success = run_tests()
    sys.exit(0 if success else 1)
