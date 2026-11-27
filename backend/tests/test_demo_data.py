"""
CardioAssist - Synthetic Demo Data Verification Test Suite
==========================================================
Tests and verifies that:
1. 3 Demo Doctors exist with unique emails, roles, and specializations.
2. 10 Demo Patients exist with unique emails, roles, and assigned doctors.
3. 10 XGBoost ML risk assessments exist with real predictions and SHAP factors.
4. 10 Synthetic Medical Report PDFs are stored in MongoDB GridFS and retrievable.
5. 10 Scheduled Follow-up appointments exist.
6. Role-based data isolation and doctor-patient assignment access rules are enforced:
   - Assigned doctor can view their patients and reports.
   - Unassigned doctor cannot view another doctor's patients or reports (403).
   - Patient can view own records and reports.
   - Patient cannot view another patient's records or reports (403).
   - Unauthenticated requests are rejected (401).
"""

import os
import sys
import unittest
import json

# Ensure backend root is on sys.path
BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

# Set test environment
os.environ['STORAGE_BACKEND'] = 'mongodb_gridfs'

from app import app
from database.db import get_users_collection, get_patients_collection, get_assessments_collection, get_reports_collection, get_followups_collection
from services.storage_service import get_storage, GridFSStorage

class TestDemoDataAndAccessControl(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        app.config['TESTING'] = True
        cls.client = app.test_client()
        cls.users_col = get_users_collection()
        cls.patients_col = get_patients_collection()
        cls.assessments_col = get_assessments_collection()
        cls.reports_col = get_reports_collection()
        cls.followups_col = get_followups_collection()
        cls.storage = get_storage()

    def get_jwt_token(self, email, password):
        """Helper to log in and retrieve JWT token."""
        res = self.client.post('/api/login', json={'email': email, 'password': password})
        self.assertEqual(res.status_code, 200, f"Login failed for {email}: {res.get_json()}")
        data = res.get_json()
        self.assertTrue(data.get('success'))
        return data.get('token')

    # =========================================================================
    # 1. DOCTOR DATA VERIFICATION
    # =========================================================================
    def test_01_demo_doctors_exist_and_configured(self):
        """Verify 3 demo doctors exist with correct specialties and departments."""
        expected_doctors = [
            ("dr.sharma@cardioassist.demo", "Dr. Rajesh Sharma", "Cardiology"),
            ("dr.iyer@cardioassist.demo", "Dr. Ananya Iyer", "General Medicine"),
            ("dr.rao@cardioassist.demo", "Dr. Vikramaditya Rao", "Internal Medicine")
        ]
        for email, name, specialty in expected_doctors:
            doc = self.users_col.find_one({"email": email})
            self.assertIsNotNone(doc, f"Doctor {email} not found in database.")
            self.assertEqual(doc.get('role'), 'doctor')
            self.assertEqual(doc.get('name'), name)
            self.assertEqual(doc.get('specialty'), specialty)
            # Ensure password was hashed and not plaintext
            self.assertTrue(doc.get('password', '').startswith(('scrypt:', 'pbkdf2:')), "Password is not securely hashed.")

    # =========================================================================
    # 2. PATIENT DATA VERIFICATION
    # =========================================================================
    def test_02_demo_patients_exist_and_assigned(self):
        """Verify 10 demo patients exist with valid profiles and assigned doctors."""
        demo_patient_emails = [
            "sunita.rao@cardioassist.demo",
            "rohan.varma@cardioassist.demo",
            "harish.mehta@cardioassist.demo",
            "kavita.desai@cardioassist.demo",
            "deepak.joshi@cardioassist.demo",
            "pooja.nambiar@cardioassist.demo",
            "sanjay.kulkarni@cardioassist.demo",
            "arun.patel@cardioassist.demo",
            "meenakshi.sundaram@cardioassist.demo",
            "rajendra.prasad@cardioassist.demo"
        ]
        for email in demo_patient_emails:
            u = self.users_col.find_one({"email": email})
            self.assertIsNotNone(u, f"User {email} not found.")
            self.assertEqual(u.get('role'), 'patient')

            pid = str(u['_id'])
            pat = self.patients_col.find_one({"_id": pid})
            self.assertIsNotNone(pat, f"Patient profile for {email} not found.")
            self.assertTrue(bool(pat.get('doctor_id')), f"Patient {email} has no doctor_id assigned.")
            self.assertTrue(bool(pat.get('doctor_name')), f"Patient {email} has no doctor_name.")
            self.assertIn(pat.get('riskLevel'), ['Low', 'Moderate', 'High'])
            self.assertIsNotNone(pat.get('riskScore'))

    # =========================================================================
    # 3. REAL XGBOOST ASSESSMENTS VERIFICATION
    # =========================================================================
    def test_03_real_xgboost_assessments_exist(self):
        """Verify 10 assessments exist with real XGBoost predictions and SHAP factors."""
        demo_patients = list(self.users_col.find({"email": {"$regex": r"@cardioassist\.demo$"}, "role": "patient"}))
        self.assertEqual(len(demo_patients), 10, "Expected exactly 10 demo patients.")

        risk_distribution = {"Low": 0, "Moderate": 0, "High": 0}

        for pat in demo_patients:
            pid = str(pat['_id'])
            asm = self.assessments_col.find_one({"patient_id": pid})
            self.assertIsNotNone(asm, f"Assessment for patient {pat['email']} not found.")
            self.assertIn('riskLevel', asm)
            self.assertIn('riskScore', asm)
            self.assertIn('shap_factors', asm)
            self.assertIn('concerns', asm)
            self.assertIn('priority', asm)
            self.assertGreater(len(asm['shap_factors']), 0, f"SHAP factors missing for {pat['email']}")

            r_level = asm['riskLevel']
            self.assertIn(r_level, risk_distribution)
            risk_distribution[r_level] += 1

        # Check mix of Low, Moderate, and High risks
        self.assertGreater(risk_distribution['Low'], 0, "Expected at least 1 Low risk patient.")
        self.assertGreater(risk_distribution['Moderate'], 0, "Expected at least 1 Moderate risk patient.")
        self.assertGreater(risk_distribution['High'], 0, "Expected at least 1 High risk patient.")

    # =========================================================================
    # 4. GRIDFS STORAGE & REPORT VERIFICATION
    # =========================================================================
    def test_04_synthetic_reports_stored_in_gridfs(self):
        """Verify 10 synthetic reports exist in GridFS and contain extracted values."""
        demo_patients = list(self.users_col.find({"email": {"$regex": r"@cardioassist\.demo$"}, "role": "patient"}))
        self.assertEqual(len(demo_patients), 10)

        for pat in demo_patients:
            pid = str(pat['_id'])
            report = self.reports_col.find_one({"patient_id": pid})
            self.assertIsNotNone(report, f"Report for patient {pat['email']} not found.")
            st_fn = report.get('stored_filename')
            self.assertTrue(bool(st_fn), f"No stored_filename for patient {pat['email']}.")

            # Verify file actually exists in storage
            self.assertTrue(self.storage.file_exists(st_fn), f"File {st_fn} not found in storage.")

            # Verify extracted values
            ev = report.get('extracted_values', {})
            self.assertIn('bloodPressure', ev)
            self.assertIn('cholesterol', ev)
            self.assertIn('bloodSugar', ev)
            self.assertIn('heartRate', ev)

    # =========================================================================
    # 5. FOLLOW-UP APPOINTMENTS VERIFICATION
    # =========================================================================
    def test_05_followup_appointments_exist(self):
        """Verify 10 follow-up appointments exist in database."""
        demo_patients = list(self.users_col.find({"email": {"$regex": r"@cardioassist\.demo$"}, "role": "patient"}))
        for pat in demo_patients:
            pid = str(pat['_id'])
            fol = self.followups_col.find_one({"patient_id": pid})
            self.assertIsNotNone(fol, f"Followup for patient {pat['email']} not found.")
            self.assertEqual(fol.get('status'), 'Scheduled')
            self.assertTrue(bool(fol.get('scheduled_date')))

    # =========================================================================
    # 6. AUTHENTICATED API ACCESS & STRICT DATA ISOLATION
    # =========================================================================
    def test_06_doctor_access_control(self):
        """Verify doctor can only view assigned patients and cannot view other patients."""
        # Log in as Dr. Sharma (Cardiology)
        sharma_token = self.get_jwt_token("dr.sharma@cardioassist.demo", "DoctorPass@123")
        headers = {"Authorization": f"Bearer {sharma_token}"}

        # Dr. Sharma views his patient list
        res = self.client.get('/api/doctor/patients', headers=headers)
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertTrue(data.get('success'))
        sharma_patients = data.get('patients', [])
        # Dr. Sharma should have 4 assigned patients
        self.assertEqual(len(sharma_patients), 4)
        sharma_pids = [p['id'] for p in sharma_patients]

        # Find a patient assigned to Dr. Iyer (e.g. Deepak Joshi)
        iyer_pat_user = self.users_col.find_one({"email": "deepak.joshi@cardioassist.demo"})
        iyer_pid = str(iyer_pat_user['_id'])

        # Dr. Sharma attempts to view Deepak Joshi's overview -> MUST return 403 Forbidden
        res_cross = self.client.get(f'/api/patients/{iyer_pid}/overview', headers=headers)
        self.assertEqual(res_cross.status_code, 403, "Dr. Sharma was able to view Dr. Iyer's patient!")

    def test_07_patient_access_control_and_report_download(self):
        """Verify patient can only access own data and report download requires auth."""
        # Log in as Sunita Rao
        sunita_user = self.users_col.find_one({"email": "sunita.rao@cardioassist.demo"})
        sunita_pid = str(sunita_user['_id'])
        sunita_token = self.get_jwt_token("sunita.rao@cardioassist.demo", "PatientPass@123")
        sunita_headers = {"Authorization": f"Bearer {sunita_token}"}

        # Sunita views her own overview -> 200 OK
        res = self.client.get(f'/api/patients/{sunita_pid}/overview', headers=sunita_headers)
        self.assertEqual(res.status_code, 200)
        overview = res.get_json()
        self.assertTrue(overview.get('success'))
        self.assertEqual(overview['patient']['id'], sunita_pid)
        self.assertEqual(overview['assigned_doctor']['name'], "Dr. Rajesh Sharma")

        # Get Sunita's report stored filename
        sunita_report = self.reports_col.find_one({"patient_id": sunita_pid})
        self.assertIsNotNone(sunita_report)
        st_filename = sunita_report['stored_filename']

        # Sunita downloads her own report via Bearer token -> 200 OK with PDF bytes
        res_file = self.client.get(f'/api/reports/file/{st_filename}', headers=sunita_headers)
        self.assertEqual(res_file.status_code, 200)
        self.assertEqual(res_file.content_type, 'application/pdf')
        # Check that PDF content starts with '%PDF'
        self.assertTrue(res_file.data.startswith(b'%PDF'), "Downloaded content is not a valid PDF.")

        # Log in as Rohan Varma
        rohan_token = self.get_jwt_token("rohan.varma@cardioassist.demo", "PatientPass@123")
        rohan_headers = {"Authorization": f"Bearer {rohan_token}"}

        # Rohan attempts to access Sunita's overview -> 403 Forbidden
        res_cross = self.client.get(f'/api/patients/{sunita_pid}/overview', headers=rohan_headers)
        self.assertEqual(res_cross.status_code, 403, "Rohan was able to view Sunita's overview!")

        # Rohan attempts to download Sunita's report -> 403 Forbidden
        res_file_cross = self.client.get(f'/api/reports/file/{st_filename}', headers=rohan_headers)
        self.assertEqual(res_file_cross.status_code, 403, "Rohan was able to download Sunita's report file!")

        # Unauthenticated request (no token) -> 401 Unauthorized
        res_anon = self.client.get(f'/api/reports/file/{st_filename}')
        self.assertEqual(res_anon.status_code, 401, "Anonymous request was not rejected with 401!")

if __name__ == '__main__':
    unittest.main()
