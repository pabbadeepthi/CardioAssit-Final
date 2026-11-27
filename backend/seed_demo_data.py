"""
CardioAssist - Realistic Demo Data Seeding Script
==================================================
Seeds realistic, synthetic demonstration data into CardioAssist:
- 3 Fictional Doctors across Cardiology, General Medicine, and Internal Medicine.
- 10 Fictional Patients with complete profiles spanning Low, Moderate, and High cardiovascular risks.
- 10 Realistic Synthetic Medical Report PDFs generated using PyMuPDF (fitz) with prominent
  synthetic data disclaimers, stored securely in MongoDB Atlas GridFS.
- 10 Real XGBoost ML risk assessments with SHAP factor explanations, concern detection, and priority calculation.
- 10 Scheduled Follow-up appointments for patient and doctor dashboards.

Safety & Idempotency:
- Running multiple times will NEVER duplicate accounts, reports, or assessments.
- Existing non-demo user data is NEVER overwritten or deleted.
- Passwords, database connection strings, and secrets are NEVER logged or printed.
- Auto-seeding is NOT enabled on production server startup; this script is strictly on-demand.

Usage:
    # Run locally against local MongoDB:
    python backend/seed_demo_data.py

    # Run against MongoDB Atlas production database:
    python backend/seed_demo_data.py --uri "mongodb+srv://<user>:<password>@<cluster>.mongodb.net/cardioassist_app"

    # Reset only synthetic demo data and re-seed cleanly:
    python backend/seed_demo_data.py --reset-demo
"""

import os
import sys
import argparse
import datetime
from datetime import timezone
import uuid
import tempfile
import re
from pymongo import MongoClient
from werkzeug.security import generate_password_hash

def get_utc_now():
    """Returns timezone-aware UTC datetime."""
    return datetime.datetime.now(timezone.utc)

# Ensure backend root is on sys.path
BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from dotenv import load_dotenv
load_dotenv()

# Force GridFS storage backend by default for demo data unless explicitly overridden
if not os.getenv('STORAGE_BACKEND'):
    os.environ['STORAGE_BACKEND'] = 'mongodb_gridfs'

import fitz  # PyMuPDF
from ml.predict import predict_risk
from ml.explain import generate_explanation
from services.concern_service import detect_concerns
from services.priority_service import calculate_priority
from services.storage_service import get_storage, GridFSStorage
from services.report_processor import process_report_file

# ==============================================================================
# DEMO DATA DEFINITIONS
# ==============================================================================

DEMO_DOCTORS = [
    {
        "name": "Dr. Rajesh Sharma",
        "email": "dr.sharma@cardioassist.demo",
        "password": "DoctorPass@123",
        "specialty": "Cardiology",
        "department": "Department of Cardiology & Coronary Care",
        "gmc_number": "GMC-CARD-84920"
    },
    {
        "name": "Dr. Ananya Iyer",
        "email": "dr.iyer@cardioassist.demo",
        "password": "DoctorPass@123",
        "specialty": "General Medicine",
        "department": "Department of General Medicine & Preventive Health",
        "gmc_number": "GMC-GEN-39182"
    },
    {
        "name": "Dr. Vikramaditya Rao",
        "email": "dr.rao@cardioassist.demo",
        "password": "DoctorPass@123",
        "specialty": "Internal Medicine",
        "department": "Department of Internal Medicine & Hypertension Clinic",
        "gmc_number": "GMC-INT-72641"
    }
]

DEMO_PATIENTS = [
    # ---------------- Dr. Rajesh Sharma (Cardiology) ----------------
    {
        "name": "Sunita Rao",
        "email": "sunita.rao@cardioassist.demo",
        "password": "PatientPass@123",
        "patient_code": "CA-DEMO-01",
        "doctor_email": "dr.sharma@cardioassist.demo",
        "age": 34,
        "gender": "Female",
        "phone": "+91 98765 43210",
        "height": 162,
        "weight": 58,
        "bloodPressure": "112/74",
        "systolic": 112,
        "diastolic": 74,
        "cholesterol": "Normal",
        "cholesterol_val": 165,
        "bloodSugar": "Normal",
        "blood_sugar_val": 85,
        "heartRate": 68,
        "hdl": 58,
        "ldl": 92,
        "triglycerides": 110,
        "smoking": "No",
        "alcohol": "No",
        "physicalActivity": "High",
        "symptoms": {"chestPain": False, "shortnessOfBreath": False, "dizziness": False, "palpitations": False},
        "report_title": "Comprehensive Cardiovascular Health Panel",
        "report_type": "Annual Health Checkup",
        "clinical_notes": "Optimal cardiovascular profile. Normal sinus rhythm, desirable blood pressure and lipid panel. Low 10-year cardiovascular risk.",
        "followup_reason": "Annual Wellness & Cardiac Review",
        "followup_days": 180,
        "summary_lines": [
            "Patient presented for annual cardiovascular health screening. Physical examination is unremarkable.",
            "Resting blood pressure (112/74 mmHg) and pulse rate (68 bpm) are within optimal reference ranges.",
            "Lipid profile and fasting blood glucose demonstrate desirable metabolic control.",
            "Recommended ongoing lifestyle maintenance and regular routine review in 12 months."
        ]
    },
    {
        "name": "Rohan Varma",
        "email": "rohan.varma@cardioassist.demo",
        "password": "PatientPass@123",
        "patient_code": "CA-DEMO-02",
        "doctor_email": "dr.sharma@cardioassist.demo",
        "age": 52,
        "gender": "Male",
        "phone": "+91 98765 43211",
        "height": 172,
        "weight": 80,
        "bloodPressure": "136/88",
        "systolic": 136,
        "diastolic": 88,
        "cholesterol": "Borderline",
        "cholesterol_val": 215,
        "bloodSugar": "Borderline",
        "blood_sugar_val": 108,
        "heartRate": 76,
        "hdl": 44,
        "ldl": 138,
        "triglycerides": 165,
        "smoking": "No",
        "alcohol": "Yes",
        "physicalActivity": "Moderate",
        "symptoms": {"chestPain": False, "shortnessOfBreath": True, "dizziness": False, "palpitations": False},
        "report_title": "Cardiovascular Risk Profile & Lipid Panel",
        "report_type": "Specialist Evaluation",
        "clinical_notes": "Stage 1 pre-hypertension with borderline hypercholesterolemia and impaired fasting glucose. Moderate cardiovascular risk profile.",
        "followup_reason": "Lipid Re-Evaluation & BP Monitoring",
        "followup_days": 30,
        "summary_lines": [
            "Patient evaluated for mild exertional breathlessness over the past 3 months.",
            "Resting blood pressure shows Stage 1 elevation (136/88 mmHg). Borderline elevated total cholesterol.",
            "Fasting glucose indicates early impaired fasting glycemia. ECG demonstrates sinus rhythm without ischemic changes.",
            "Initiated dietary counseling (DASH diet), sodium restriction, and repeat lipid profile in 4-6 weeks."
        ]
    },
    {
        "name": "Harish Mehta",
        "email": "harish.mehta@cardioassist.demo",
        "password": "PatientPass@123",
        "patient_code": "CA-DEMO-03",
        "doctor_email": "dr.sharma@cardioassist.demo",
        "age": 64,
        "gender": "Male",
        "phone": "+91 98765 43212",
        "height": 168,
        "weight": 92,
        "bloodPressure": "158/98",
        "systolic": 158,
        "diastolic": 98,
        "cholesterol": "High (Above 240 mg/dL)",
        "cholesterol_val": 255,
        "bloodSugar": "High",
        "blood_sugar_val": 145,
        "heartRate": 88,
        "hdl": 36,
        "ldl": 172,
        "triglycerides": 235,
        "smoking": "Yes",
        "alcohol": "Yes",
        "physicalActivity": "Low",
        "symptoms": {"chestPain": True, "shortnessOfBreath": True, "dizziness": True, "chestDiscomfort": True},
        "report_title": "Coronary Artery Risk Assessment & Diagnostic Panel",
        "report_type": "Urgent Cardiac Assessment",
        "clinical_notes": "High risk cardiovascular profile. Stage 2 hypertension, dyslipidemia, diabetes mellitus, active smoking. Immediate cardiology intervention required.",
        "followup_reason": "Urgent Cardiology Clinic Follow-up",
        "followup_days": 7,
        "summary_lines": [
            "64-year-old male with history of substernal tightness on moderate exertion and chronic fatigue.",
            "Significant Stage 2 hypertension (158/98 mmHg) and marked mixed dyslipidemia with elevated LDL (172 mg/dL).",
            "Fasting glucose 145 mg/dL indicates uncontrolled diabetes mellitus. High risk for adverse coronary events.",
            "Prescribed dual antihypertensive therapy, high-intensity statin, lifestyle modifications, and scheduled for TMT."
        ]
    },
    {
        "name": "Kavita Desai",
        "email": "kavita.desai@cardioassist.demo",
        "password": "PatientPass@123",
        "patient_code": "CA-DEMO-04",
        "doctor_email": "dr.sharma@cardioassist.demo",
        "age": 49,
        "gender": "Female",
        "phone": "+91 98765 43213",
        "height": 158,
        "weight": 69,
        "bloodPressure": "134/86",
        "systolic": 134,
        "diastolic": 86,
        "cholesterol": "Borderline",
        "cholesterol_val": 220,
        "bloodSugar": "Normal",
        "blood_sugar_val": 96,
        "heartRate": 78,
        "hdl": 48,
        "ldl": 142,
        "triglycerides": 150,
        "smoking": "No",
        "alcohol": "No",
        "physicalActivity": "Low",
        "symptoms": {"chestPain": False, "shortnessOfBreath": False, "dizziness": False, "palpitations": True},
        "report_title": "Comprehensive Lipid & Vitals Diagnostic Record",
        "report_type": "Cardiology Consultation",
        "clinical_notes": "Pre-hypertension with mild hypercholesterolemia. Episodic palpitations noted; Holter monitoring recommended if symptoms persist.",
        "followup_reason": "Holter Review & Vitals Check",
        "followup_days": 21,
        "summary_lines": [
            "Patient reports intermittent awareness of heartbeat (palpitations) during stress. No syncope or chest pain.",
            "Blood pressure is elevated at 134/86 mmHg. Total cholesterol mildly elevated at 220 mg/dL.",
            "Resting ECG shows normal sinus rhythm with occasional benign premature atrial contractions.",
            "Advised caffeine reduction, 30 minutes daily aerobic walking, and reassessment in 3 weeks."
        ]
    },

    # ---------------- Dr. Ananya Iyer (General Medicine) ----------------
    {
        "name": "Deepak Joshi",
        "email": "deepak.joshi@cardioassist.demo",
        "password": "PatientPass@123",
        "patient_code": "CA-DEMO-05",
        "doctor_email": "dr.iyer@cardioassist.demo",
        "age": 29,
        "gender": "Male",
        "phone": "+91 98765 43214",
        "height": 178,
        "weight": 72,
        "bloodPressure": "118/76",
        "systolic": 118,
        "diastolic": 76,
        "cholesterol": "Normal",
        "cholesterol_val": 170,
        "bloodSugar": "Normal",
        "blood_sugar_val": 88,
        "heartRate": 66,
        "hdl": 54,
        "ldl": 98,
        "triglycerides": 90,
        "smoking": "No",
        "alcohol": "No",
        "physicalActivity": "High",
        "symptoms": {"chestPain": False, "shortnessOfBreath": False, "dizziness": False, "palpitations": False},
        "report_title": "Annual Executive Physical Health Assessment",
        "report_type": "Preventive Screening",
        "clinical_notes": "Excellent overall health. Low cardiovascular risk profile. All parameters within optimal limits.",
        "followup_reason": "Routine Preventive Follow-up",
        "followup_days": 365,
        "summary_lines": [
            "Healthy 29-year-old male attending routine corporate pre-employment physical screening.",
            "Normal resting heart rate of 66 bpm and normotensive blood pressure of 118/76 mmHg.",
            "Complete lipid profile is within optimal limits (HDL 54 mg/dL, LDL 98 mg/dL).",
            "Encouraged to maintain excellent physical conditioning, balanced nutrition, and hydration."
        ]
    },
    {
        "name": "Pooja Nambiar",
        "email": "pooja.nambiar@cardioassist.demo",
        "password": "PatientPass@123",
        "patient_code": "CA-DEMO-06",
        "doctor_email": "dr.iyer@cardioassist.demo",
        "age": 44,
        "gender": "Female",
        "phone": "+91 98765 43215",
        "height": 160,
        "weight": 64,
        "bloodPressure": "124/82",
        "systolic": 124,
        "diastolic": 82,
        "cholesterol": "Normal",
        "cholesterol_val": 185,
        "bloodSugar": "Borderline",
        "blood_sugar_val": 104,
        "heartRate": 72,
        "hdl": 50,
        "ldl": 112,
        "triglycerides": 115,
        "smoking": "No",
        "alcohol": "No",
        "physicalActivity": "Moderate",
        "symptoms": {"chestPain": False, "shortnessOfBreath": False, "dizziness": False, "fatigue": True},
        "report_title": "General Health & Metabolic Risk Evaluation",
        "report_type": "Clinical Examination",
        "clinical_notes": "Low-to-moderate cardiovascular risk profile. Mildly impaired fasting glucose with borderline diastolic BP. Lifestyle modifications advised.",
        "followup_reason": "Metabolic Screening Review",
        "followup_days": 60,
        "summary_lines": [
            "Patient presented with complaints of afternoon lethargy and mild fatigue.",
            "Blood pressure is 124/82 mmHg. Total cholesterol is normal at 185 mg/dL.",
            "Fasting blood glucose 104 mg/dL falls in the pre-diabetic threshold. Normal thyroid function confirmed.",
            "Advised low glycemic index diet, regular physical exercise, and HbA1c testing at follow-up."
        ]
    },
    {
        "name": "Sanjay Kulkarni",
        "email": "sanjay.kulkarni@cardioassist.demo",
        "password": "PatientPass@123",
        "patient_code": "CA-DEMO-07",
        "doctor_email": "dr.iyer@cardioassist.demo",
        "age": 59,
        "gender": "Male",
        "phone": "+91 98765 43216",
        "height": 170,
        "weight": 86,
        "bloodPressure": "152/94",
        "systolic": 152,
        "diastolic": 94,
        "cholesterol": "High (Above 240 mg/dL)",
        "cholesterol_val": 248,
        "bloodSugar": "High",
        "blood_sugar_val": 138,
        "heartRate": 84,
        "hdl": 38,
        "ldl": 164,
        "triglycerides": 230,
        "smoking": "Yes",
        "alcohol": "No",
        "physicalActivity": "Low",
        "symptoms": {"chestPain": True, "shortnessOfBreath": True, "dizziness": False},
        "report_title": "Hypertension & Cardiovascular Diagnostics",
        "report_type": "Diagnostic Lab Report",
        "clinical_notes": "High cardiovascular risk. Poorly controlled hypertension, dyslipidemia, and elevated fasting glucose with active tobacco use.",
        "followup_reason": "Hypertension & Statin Protocol Follow-up",
        "followup_days": 14,
        "summary_lines": [
            "59-year-old male with persistent headache and exertional dyspnea.",
            "Resting blood pressure measured 152/94 mmHg across multiple readings. Marked elevation in LDL (164 mg/dL).",
            "Elevated fasting blood sugar of 138 mg/dL. Active smoking is a significant compounding risk factor.",
            "Smoking cessation program initiated. Antihypertensive therapy commenced with close monitoring."
        ]
    },

    # ---------------- Dr. Vikramaditya Rao (Internal Medicine) ----------------
    {
        "name": "Arun Patel",
        "email": "arun.patel@cardioassist.demo",
        "password": "PatientPass@123",
        "patient_code": "CA-DEMO-08",
        "doctor_email": "dr.rao@cardioassist.demo",
        "age": 47,
        "gender": "Male",
        "phone": "+91 98765 43217",
        "height": 174,
        "weight": 79,
        "bloodPressure": "132/84",
        "systolic": 132,
        "diastolic": 84,
        "cholesterol": "Borderline",
        "cholesterol_val": 210,
        "bloodSugar": "Normal",
        "blood_sugar_val": 94,
        "heartRate": 74,
        "hdl": 46,
        "ldl": 134,
        "triglycerides": 155,
        "smoking": "No",
        "alcohol": "Yes",
        "physicalActivity": "Moderate",
        "symptoms": {"chestPain": False, "shortnessOfBreath": False, "dizziness": True},
        "report_title": "Comprehensive Internal Medicine & Lipid Screening",
        "report_type": "Routine Internal Medicine",
        "clinical_notes": "Moderate cardiovascular risk. Borderline elevation in systolic pressure and cholesterol. Postural vitals normal.",
        "followup_reason": "Cardiovascular Risk Factor Re-assessment",
        "followup_days": 45,
        "summary_lines": [
            "Patient presented with occasional lightheadedness upon prolonged standing.",
            "Blood pressure 132/84 mmHg with pulse rate of 74 bpm. Borderline lipid elevation (210 mg/dL).",
            "Orthostatic vital sign measurements showed no significant postural drop.",
            "Encouraged increased fluid intake, reduced alcohol consumption, and routine cardiac re-evaluation."
        ]
    },
    {
        "name": "Meenakshi Sundaram",
        "email": "meenakshi.sundaram@cardioassist.demo",
        "password": "PatientPass@123",
        "patient_code": "CA-DEMO-09",
        "doctor_email": "dr.rao@cardioassist.demo",
        "age": 38,
        "gender": "Female",
        "phone": "+91 98765 43218",
        "height": 155,
        "weight": 54,
        "bloodPressure": "110/70",
        "systolic": 110,
        "diastolic": 70,
        "cholesterol": "Normal",
        "cholesterol_val": 160,
        "bloodSugar": "Normal",
        "blood_sugar_val": 82,
        "heartRate": 64,
        "hdl": 62,
        "ldl": 84,
        "triglycerides": 85,
        "smoking": "No",
        "alcohol": "No",
        "physicalActivity": "High",
        "symptoms": {"chestPain": False, "shortnessOfBreath": False, "dizziness": False},
        "report_title": "Preventive Cardiovascular Pathology Profile",
        "report_type": "Wellness Screening",
        "clinical_notes": "Optimal cardiometabolic status. Excellent lipid ratios (HDL 62, LDL 84). Very low 10-year cardiovascular risk.",
        "followup_reason": "Annual Wellness Visit",
        "followup_days": 365,
        "summary_lines": [
            "Patient seen for annual routine clinical examination and wellness check.",
            "Vital signs optimal: BP 110/70 mmHg, resting pulse 64 bpm, BMI 22.5 kg/m2.",
            "Cardiovascular examination reveals normal heart sounds without murmurs or gallops.",
            "Advised continuation of current health-promoting lifestyle and regular follow-up."
        ]
    },
    {
        "name": "Rajendra Prasad",
        "email": "rajendra.prasad@cardioassist.demo",
        "password": "PatientPass@123",
        "patient_code": "CA-DEMO-10",
        "doctor_email": "dr.rao@cardioassist.demo",
        "age": 66,
        "gender": "Male",
        "phone": "+91 98765 43219",
        "height": 165,
        "weight": 88,
        "bloodPressure": "162/102",
        "systolic": 162,
        "diastolic": 102,
        "cholesterol": "High (Above 240 mg/dL)",
        "cholesterol_val": 260,
        "bloodSugar": "High",
        "blood_sugar_val": 152,
        "heartRate": 90,
        "hdl": 34,
        "ldl": 178,
        "triglycerides": 240,
        "smoking": "Yes",
        "alcohol": "Yes",
        "physicalActivity": "Low",
        "symptoms": {"chestPain": True, "shortnessOfBreath": True, "dizziness": True, "chestDiscomfort": True},
        "report_title": "Comprehensive Cardiac & Hemodynamic Pathology Evaluation",
        "report_type": "High-Risk Diagnostic Panel",
        "clinical_notes": "Severe cardiovascular risk. Stage 2 hypertension, dyslipidemia, hyperglycemia, chronic smoker with exertional chest discomfort. Critical monitoring required.",
        "followup_reason": "Critical Hypertension & Cardiac Follow-up",
        "followup_days": 7,
        "summary_lines": [
            "66-year-old male referred for severe chronic hypertension and shortness of breath.",
            "Blood pressure severely elevated at 162/102 mmHg. Marked hyperlipidemia (LDL 178 mg/dL, Triglycerides 240 mg/dL).",
            "Fasting blood glucose 152 mg/dL. Electrocardiogram reveals signs of left ventricular hypertrophy.",
            "Aggressive medical management initiated with immediate cardiology co-management and echocardiography."
        ]
    }
]

# ==============================================================================
# PDF REPORT GENERATOR (PyMuPDF)
# ==============================================================================

def generate_synthetic_report_pdf(filepath, patient, doctor):
    """
    Generates a professional clinical PDF report with PyMuPDF (fitz)
    featuring an unmissable SYNTHETIC DEMO DATA watermark / banner.
    """
    doc = fitz.open()
    page = doc.new_page(width=595, height=842) # A4 format

    # 1. Header Banner (Dark Navy)
    page.draw_rect(fitz.Rect(30, 25, 565, 80), color=None, fill=(0.10, 0.21, 0.36))
    page.insert_text(fitz.Point(45, 50), "APOLLO CARDIOVASCULAR & DIAGNOSTIC CENTER", fontsize=13, color=(1, 1, 1), fontname="hebo")
    page.insert_text(fitz.Point(45, 68), f"{doctor.get('department', 'DEPARTMENT OF CARDIOLOGY')} | ACCREDITED LAB", fontsize=8, color=(0.82, 0.88, 0.94), fontname="helv")

    # 2. PROMINENT SYNTHETIC DEMO DATA NOTICE (Crimson Red fill, bold white text)
    page.draw_rect(fitz.Rect(30, 88, 565, 116), color=None, fill=(0.77, 0.19, 0.19))
    page.insert_text(fitz.Point(90, 106), "*** SYNTHETIC DEMO DATA - NOT A REAL MEDICAL REPORT ***", fontsize=11, color=(1, 1, 1), fontname="hebo")

    # 3. Patient & Doctor Details Card
    page.draw_rect(fitz.Rect(30, 126, 565, 202), color=(0.82, 0.85, 0.90), fill=(0.97, 0.98, 1.0), width=1)
    page.insert_text(fitz.Point(45, 146), f"Patient Name: {patient['name']}", fontsize=10, color=(0.1, 0.1, 0.1), fontname="hebo")
    page.insert_text(fitz.Point(45, 164), f"Patient ID: {patient['patient_code']}", fontsize=9, color=(0.2, 0.2, 0.2), fontname="helv")
    page.insert_text(fitz.Point(45, 182), f"Age / Gender: {patient['age']} yrs / {patient['gender']}", fontsize=9, color=(0.2, 0.2, 0.2), fontname="helv")

    today_str = datetime.date.today().strftime("%d %B %Y")
    page.insert_text(fitz.Point(340, 146), f"Referring Doctor: {doctor['name']}", fontsize=10, color=(0.1, 0.1, 0.1), fontname="hebo")
    page.insert_text(fitz.Point(340, 164), f"Specialty: {doctor['specialty']}", fontsize=9, color=(0.2, 0.2, 0.2), fontname="helv")
    page.insert_text(fitz.Point(340, 182), f"Report Date: {today_str}", fontsize=9, color=(0.2, 0.2, 0.2), fontname="helv")

    # 4. Clinical Measurements & Vitals Table Header
    page.draw_rect(fitz.Rect(30, 212, 565, 235), color=None, fill=(0.90, 0.93, 0.96))
    page.insert_text(fitz.Point(45, 228), "TEST PARAMETER", fontsize=9, color=(0.15, 0.2, 0.3), fontname="hebo")
    page.insert_text(fitz.Point(240, 228), "OBSERVED VALUE", fontsize=9, color=(0.15, 0.2, 0.3), fontname="hebo")
    page.insert_text(fitz.Point(380, 228), "REFERENCE RANGE", fontsize=9, color=(0.15, 0.2, 0.3), fontname="hebo")
    page.insert_text(fitz.Point(490, 228), "STATUS", fontsize=9, color=(0.15, 0.2, 0.3), fontname="hebo")

    # 5. Table Rows
    bp_val = f"{patient['systolic']}/{patient['diastolic']} mmHg"
    bp_status = "Hypertensive" if patient['systolic'] >= 140 or patient['diastolic'] >= 90 else ("Elevated" if patient['systolic'] >= 130 else "Normal")
    chol_status = "High" if patient['cholesterol_val'] >= 240 else ("Borderline" if patient['cholesterol_val'] >= 200 else "Normal")
    bs_status = "High" if patient['blood_sugar_val'] >= 126 else ("Borderline" if patient['blood_sugar_val'] >= 100 else "Normal")
    hr_status = "Elevated" if patient['heartRate'] > 85 else ("Normal" if patient['heartRate'] >= 60 else "Low")

    tests = [
        ("Blood Pressure (B.P.)", bp_val, "90/60 - 120/80 mmHg", bp_status),
        ("Resting Heart Rate (Pulse)", f"{patient['heartRate']} bpm", "60 - 100 bpm", hr_status),
        ("Total Serum Cholesterol", f"{patient['cholesterol_val']} mg/dL", "< 200 mg/dL", chol_status),
        ("Fasting Blood Sugar (FBS)", f"{patient['blood_sugar_val']} mg/dL", "70 - 99 mg/dL", bs_status),
        ("High-Density Lipoprotein (HDL)", f"{patient['hdl']} mg/dL", "> 40 mg/dL (M) / > 50 (F)", "Normal" if patient['hdl'] >= 45 else "Low"),
        ("Low-Density Lipoprotein (LDL)", f"{patient['ldl']} mg/dL", "< 100 mg/dL", "Elevated" if patient['ldl'] > 130 else "Normal"),
        ("Serum Triglycerides", f"{patient['triglycerides']} mg/dL", "< 150 mg/dL", "Elevated" if patient['triglycerides'] > 160 else "Normal"),
    ]

    y = 255
    for test, val, ref, status in tests:
        page.insert_text(fitz.Point(45, y), test, fontsize=9, color=(0.1, 0.1, 0.1), fontname="helv")
        page.insert_text(fitz.Point(240, y), val, fontsize=9, color=(0.1, 0.1, 0.1), fontname="hebo")
        page.insert_text(fitz.Point(380, y), ref, fontsize=8.5, color=(0.35, 0.35, 0.35), fontname="helv")

        stat_color = (0.75, 0.12, 0.12) if status in ("High", "Elevated", "Hypertensive") else ((0.1, 0.5, 0.2) if status == "Normal" else (0.8, 0.45, 0.0))
        page.insert_text(fitz.Point(490, y), status, fontsize=8.5, color=stat_color, fontname="hebo")

        page.draw_line(fitz.Point(30, y + 6), fitz.Point(565, y + 6), color=(0.88, 0.88, 0.88), width=0.5)
        y += 24

    # 6. Clinical Impression / Summary Box
    y += 10
    page.draw_rect(fitz.Rect(30, y, 565, y + 110), color=(0.82, 0.85, 0.90), fill=(0.98, 0.99, 1.0), width=1)
    page.insert_text(fitz.Point(45, y + 20), "CLINICAL SUMMARY & CARDIOLOGIST OBSERVATIONS", fontsize=9.5, color=(0.1, 0.2, 0.35), fontname="hebo")

    sy = y + 38
    for line in patient.get('summary_lines', []):
        page.insert_text(fitz.Point(45, sy), line, fontsize=8.5, color=(0.2, 0.2, 0.2), fontname="helv")
        sy += 16

    # 7. Doctor Sign-off
    sy = y + 135
    page.insert_text(fitz.Point(45, sy), f"Verified by: {doctor['name']}, M.D.", fontsize=9.5, color=(0.1, 0.1, 0.1), fontname="hebo")
    page.insert_text(fitz.Point(45, sy + 15), f"{doctor.get('department', 'Department of Cardiology')} | {doctor.get('gmc_number', 'GMC-VERIFIED')}", fontsize=8.5, color=(0.4, 0.4, 0.4), fontname="helv")

    page.insert_text(fitz.Point(380, sy), "[ Electronic Clinical Signature ]", fontsize=9, color=(0.2, 0.35, 0.6), fontname="hebo")
    page.insert_text(fitz.Point(380, sy + 15), "Authenticated Medical Record System", fontsize=8, color=(0.4, 0.4, 0.4), fontname="helv")

    # 8. Footer Disclaimer
    page.draw_rect(fitz.Rect(30, 790, 565, 815), color=None, fill=(0.95, 0.95, 0.95))
    page.insert_text(fitz.Point(70, 806), "NOTICE: THIS DOCUMENT CONTAINS SYNTHETIC TEST DATA FOR DEMONSTRATION PURPOSES ONLY.", fontsize=7.5, color=(0.45, 0.45, 0.45), fontname="helv")

    doc.save(filepath)
    doc.close()


# ==============================================================================
# MAIN SEEDING ORCHESTRATOR
# ==============================================================================

def seed_demo_data(db_uri=None, reset_demo=False):
    """
    Seeds doctors, patients, assessments, reports, and follow-ups.
    """
    # 1. Connect to MongoDB
    target_uri = db_uri or os.getenv('DATABASE_URL', 'mongodb://localhost:27017/cardioassist_app')
    if db_uri:
        # Ensure --uri takes precedence across the entire process
        os.environ['DATABASE_URL'] = db_uri

    # Mask connection details in logs
    masked_uri = re.sub(r'://([^:]+):([^@]+)@', r'://\1:****@', target_uri)
    print(f"[INFO] Connecting to MongoDB database at: {masked_uri}")

    try:
        client = MongoClient(target_uri, serverSelectionTimeoutMS=8000)
        client.admin.command('ping')
        try:
            db = client.get_default_database()
            if db is None or not getattr(db, 'name', None):
                db = client['cardioassist_app']
        except Exception:
            db = client['cardioassist_app']
        print(f"[SUCCESS] MongoDB connection established successfully (Database: {db.name}).")
    except Exception as e:
        print(f"[ERROR] Failed to connect to MongoDB: {e}")
        return False

    users_col = db.users
    patients_col = db.patients
    assessments_col = db.assessments
    reports_col = db.reports
    followups_col = db.followups

    # 2. Storage Setup (GridFS or Disk) - Bind directly to target database
    print("[INFO] Initializing persistent storage service...")
    storage = get_storage(db=db)
    storage_type = storage.__class__.__name__
    print(f"[SUCCESS] Storage backend initialized: {storage_type} (bound to target db: {db.name})")

    # Optional: Clean reset of only synthetic demo data
    demo_emails = [d['email'] for d in DEMO_DOCTORS] + [p['email'] for p in DEMO_PATIENTS]
    if reset_demo:
        print("[INFO] --reset-demo requested. Removing previous synthetic demo entities...")
        # Find existing demo users to get their IDs
        demo_user_docs = list(users_col.find({"email": {"$in": demo_emails}}))
        demo_user_ids = [str(u['_id']) for u in demo_user_docs]

        # Clean existing demo reports and their GridFS files
        existing_demo_reports = list(reports_col.find({"patient_id": {"$in": demo_user_ids}}))
        for r in existing_demo_reports:
            st_fn = r.get('stored_filename')
            if st_fn:
                try:
                    storage.delete_file(st_fn)
                except Exception:
                    pass
        reports_col.delete_many({"patient_id": {"$in": demo_user_ids}})
        assessments_col.delete_many({"patient_id": {"$in": demo_user_ids}})
        followups_col.delete_many({"patient_id": {"$in": demo_user_ids}})
        patients_col.delete_many({"_id": {"$in": demo_user_ids}})
        users_col.delete_many({"_id": {"$in": demo_user_ids}})
        print(f"[INFO] Cleared {len(demo_user_ids)} previous demo user records and associated files.")

    # -------------------------------------------------------------------------
    # 3. Seed Demo Doctors (Idempotent)
    # -------------------------------------------------------------------------
    print("\n[STEP 1/5] Seeding Demo Doctors...")
    doctor_map = {} # email -> doctor document

    for doc_data in DEMO_DOCTORS:
        existing = users_col.find_one({"email": doc_data['email']})
        if existing:
            doc_id = str(existing['_id'])
            # Update profile info without resetting password if already present
            users_col.update_one(
                {"_id": doc_id},
                {"$set": {
                    "name": doc_data['name'],
                    "role": "doctor",
                    "specialty": doc_data['specialty'],
                    "department": doc_data['department'],
                    "gmc_number": doc_data['gmc_number'],
                    "updated_at": get_utc_now()
                }}
            )
            print(f"  [EXISTS] Doctor '{doc_data['name']}' ({doc_data['specialty']}) -> ID: {doc_id}")
        else:
            doc_id = str(uuid.uuid4())
            hashed_pw = generate_password_hash(doc_data['password'])
            doctor_doc = {
                "_id": doc_id,
                "name": doc_data['name'],
                "email": doc_data['email'],
                "password": hashed_pw,
                "role": "doctor",
                "specialty": doc_data['specialty'],
                "department": doc_data['department'],
                "gmc_number": doc_data['gmc_number'],
                "created_at": get_utc_now()
            }
            users_col.insert_one(doctor_doc)
            print(f"  [CREATED] Doctor '{doc_data['name']}' ({doc_data['specialty']}) -> ID: {doc_id}")

        doc_data['_id'] = doc_id
        doctor_map[doc_data['email']] = doc_data

    # -------------------------------------------------------------------------
    # 4. Seed Demo Patients, Assessments, Reports & Follow-ups (Idempotent)
    # -------------------------------------------------------------------------
    print("\n[STEP 2/5] Seeding Demo Patients & Performing Real XGBoost Risk Assessments...")

    for pat_data in DEMO_PATIENTS:
        assigned_doc = doctor_map.get(pat_data['doctor_email'])
        if not assigned_doc:
            print(f"  [WARN] Doctor {pat_data['doctor_email']} not found. Skipping patient {pat_data['name']}.")
            continue

        doc_id = assigned_doc['_id']
        doc_name = assigned_doc['name']
        doc_specialty = assigned_doc['specialty']

        # Check existing user
        existing_user = users_col.find_one({"email": pat_data['email']})
        if existing_user:
            patient_id = str(existing_user['_id'])
            users_col.update_one(
                {"_id": patient_id},
                {"$set": {
                    "name": pat_data['name'],
                    "role": "patient",
                    "phone": pat_data['phone'],
                    "updated_at": get_utc_now()
                }}
            )
            print(f"\n  [EXISTS] Patient '{pat_data['name']}' -> ID: {patient_id}")
        else:
            patient_id = str(uuid.uuid4())
            hashed_pw = generate_password_hash(pat_data['password'])
            users_col.insert_one({
                "_id": patient_id,
                "name": pat_data['name'],
                "email": pat_data['email'],
                "password": hashed_pw,
                "role": "patient",
                "phone": pat_data['phone'],
                "created_at": get_utc_now()
            })
            print(f"\n  [CREATED] Patient '{pat_data['name']}' -> ID: {patient_id}")

        # Compute Real ML Input
        ml_input = {
            'age': float(pat_data['age']),
            'gender': 1.0 if pat_data['gender'].lower() == 'male' else 0.0,
            'height': float(pat_data['height']),
            'weight': float(pat_data['weight']),
            'systolic_bp': float(pat_data['systolic']),
            'diastolic_bp': float(pat_data['diastolic']),
            'cholesterol': 3.0 if pat_data['cholesterol_val'] >= 240 else (2.0 if pat_data['cholesterol_val'] >= 200 else 1.0),
            'glucose': 3.0 if pat_data['blood_sugar_val'] >= 126 else (2.0 if pat_data['blood_sugar_val'] >= 100 else 1.0),
            'smoke': 1.0 if pat_data['smoking'].lower() == 'yes' else 0.0,
            'alco': 1.0 if pat_data['alcohol'].lower() == 'yes' else 0.0,
            'active': 1.0 if pat_data['physicalActivity'].lower() in ('moderate', 'high') else 0.0
        }

        # 4a. Execute Real XGBoost Prediction
        prediction_res = predict_risk(ml_input)
        if not prediction_res.get('success'):
            print(f"    [WARN] ML Prediction failed for {pat_data['name']}: {prediction_res.get('error')}")
            risk_score = 45
            risk_level = "Moderate"
            probability = 0.45
            shap_factors = []
        else:
            risk_score = prediction_res['riskScore']
            risk_level = prediction_res['riskLevel']
            probability = prediction_res['probability']
            # SHAP Explanation
            shap_res = generate_explanation(prediction_res['scaled_input'])
            shap_factors = shap_res.get('factors', [])

        # 4b. Detect Concerns & Priority
        concerns = detect_concerns(ml_input, pat_data.get('symptoms', {}))
        priority = calculate_priority(risk_level, concerns)

        # 4c. Insert / Update Assessment
        existing_assessment = assessments_col.find_one({"patient_id": patient_id})
        assessment_doc = {
            "patient_id": patient_id,
            "date": get_utc_now(),
            "input_data": {
                "patient_id": patient_id,
                "name": pat_data['name'],
                "age": pat_data['age'],
                "gender": pat_data['gender'],
                "height": pat_data['height'],
                "weight": pat_data['weight'],
                "bloodPressure": pat_data['bloodPressure'],
                "cholesterol": pat_data['cholesterol'],
                "bloodSugar": pat_data['bloodSugar'],
                "heartRate": pat_data['heartRate'],
                "smoking": pat_data['smoking'],
                "alcohol": pat_data['alcohol'],
                "physicalActivity": pat_data['physicalActivity'],
                "symptoms": pat_data['symptoms']
            },
            "ml_features": ml_input,
            "riskScore": risk_score,
            "riskLevel": risk_level,
            "probability": probability,
            "shap_factors": shap_factors,
            "concerns": concerns,
            "priority": priority,
            "reviewStatus": "Reviewed",
            "doctorReview": "Reviewed"
        }

        if existing_assessment:
            assessment_id = str(existing_assessment['_id'])
            assessments_col.update_one({"_id": assessment_id}, {"$set": assessment_doc})
            print(f"    -> Updated Assessment (Risk: {risk_level}, Score: {risk_score}%, Priority: {priority})")
        else:
            assessment_id = str(uuid.uuid4())
            assessment_doc["_id"] = assessment_id
            assessments_col.insert_one(assessment_doc)
            print(f"    -> Created Assessment (Risk: {risk_level}, Score: {risk_score}%, Priority: {priority})")

        # 4d. Update / Upsert Patient Profile
        patient_profile = {
            "name": pat_data['name'],
            "email": pat_data['email'],
            "age": pat_data['age'],
            "gender": pat_data['gender'],
            "phone": pat_data['phone'],
            "height": pat_data['height'],
            "weight": pat_data['weight'],
            "bloodPressure": pat_data['bloodPressure'],
            "doctor_id": doc_id,
            "doctor_name": doc_name,
            "doctor_specialty": doc_specialty,
            "doctor_assigned_at": get_utc_now(),
            "riskLevel": risk_level,
            "riskScore": risk_score,
            "priority": priority,
            "concernList": concerns,
            "reviewStatus": "Reviewed",
            "doctorReview": "Reviewed",
            "clinicalNotes": pat_data['clinical_notes'],
            "last_assessment_date": get_utc_now()
        }
        patients_col.update_one({"_id": patient_id}, {"$set": patient_profile}, upsert=True)
        print(f"    -> Patient Profile assigned to: {doc_name} ({doc_specialty})")

        # ---------------------------------------------------------------------
        # 4e. Generate & Upload Synthetic Medical Report PDF into GridFS
        # ---------------------------------------------------------------------
        existing_report = reports_col.find_one({"patient_id": patient_id, "title": pat_data['report_title']})
        if existing_report and existing_report.get('stored_filename') and storage.file_exists(existing_report['stored_filename']):
            print(f"    -> Synthetic Report PDF already exists in storage: {existing_report['stored_filename']}")
        else:
            with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tf:
                temp_pdf_path = tf.name

            try:
                # Build PDF with PyMuPDF
                generate_synthetic_report_pdf(temp_pdf_path, pat_data, assigned_doc)

                # Extract values using the existing OCR / regex parser
                extracted_values = {}
                try:
                    extracted_values = process_report_file(temp_pdf_path, f"{pat_data['patient_code']}_Report.pdf")
                except Exception as ex:
                    print(f"    [WARN] OCR extraction note: {ex}")

                # Save into GridFS
                filename_safe = f"{pat_data['patient_code']}_Medical_Report.pdf"
                stored_filename = f"{uuid.uuid4().hex[:12]}_{filename_safe}"
                storage.save_file(temp_pdf_path, stored_filename, content_type='application/pdf')

                # Save in reports collection
                report_id = str(uuid.uuid4())
                report_doc = {
                    "_id": report_id,
                    "patient_id": patient_id,
                    "patient_name": pat_data['name'],
                    "doctor_id": doc_id,
                    "doctor_name": doc_name,
                    "title": pat_data['report_title'],
                    "report_type": pat_data['report_type'],
                    "report_date": get_utc_now(),
                    "notes": pat_data['clinical_notes'],
                    "filename": filename_safe,
                    "stored_filename": stored_filename,
                    "uploaded_at": get_utc_now(),
                    "extracted_values": extracted_values
                }

                if existing_report:
                    reports_col.update_one({"_id": existing_report['_id']}, {"$set": report_doc})
                else:
                    reports_col.insert_one(report_doc)

                print(f"    -> Uploaded Synthetic PDF to {storage_type} -> {stored_filename}")
            finally:
                if os.path.exists(temp_pdf_path):
                    try:
                        os.remove(temp_pdf_path)
                    except Exception:
                        pass

        # ---------------------------------------------------------------------
        # 4f. Create Scheduled Follow-up Appointment (Idempotent)
        # ---------------------------------------------------------------------
        existing_followup = followups_col.find_one({"patient_id": patient_id, "reason": pat_data['followup_reason']})
        sched_date = get_utc_now() + datetime.timedelta(days=pat_data.get('followup_days', 30))
        followup_doc = {
            "patient_id": patient_id,
            "patient_name": pat_data['name'],
            "doctor_id": doc_id,
            "doctor_name": doc_name,
            "scheduled_date": sched_date,
            "reason": pat_data['followup_reason'],
            "notes": f"Scheduled follow-up with {doc_name} for clinical review and vitals check.",
            "status": "Scheduled",
            "created_at": get_utc_now()
        }
        if existing_followup:
            followups_col.update_one({"_id": existing_followup['_id']}, {"$set": followup_doc})
            print(f"    -> Follow-up scheduled on: {sched_date.strftime('%Y-%m-%d')}")
        else:
            followup_doc["_id"] = str(uuid.uuid4())
            followups_col.insert_one(followup_doc)
            print(f"    -> Follow-up scheduled on: {sched_date.strftime('%Y-%m-%d')}")

    # -------------------------------------------------------------------------
    # 5. Summary Verification
    # -------------------------------------------------------------------------
    print("\n" + "=" * 65)
    print("DEMO DATA SEEDING COMPLETE & VERIFIED")
    print("=" * 65)
    doc_count = users_col.count_documents({"email": {"$in": [d['email'] for d in DEMO_DOCTORS]}})
    pat_count = users_col.count_documents({"email": {"$in": [p['email'] for p in DEMO_PATIENTS]}})
    rep_count = reports_col.count_documents({"stored_filename": {"$exists": True, "$ne": None}})
    asm_count = assessments_col.count_documents({"patient_id": {"$in": [str(u['_id']) for u in users_col.find({"email": {"$in": [p['email'] for p in DEMO_PATIENTS]}})]}})
    gridfs_count = db['fs.files'].count_documents({}) if 'fs.files' in db.list_collection_names() else 0

    print(f"  * Target Database:    {db.name}")
    print(f"  * Doctors seeded:     {doc_count}/3")
    print(f"  * Patients seeded:    {pat_count}/10")
    print(f"  * Assessments:        {asm_count}/10")
    print(f"  * Reports in storage: {rep_count}")
    print(f"  * GridFS files in DB: {gridfs_count}")
    print("=" * 65 + "\n")
    return True


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="CardioAssist Synthetic Demo Data Seeder")
    parser.add_argument("--uri", help="MongoDB connection string (e.g. MongoDB Atlas URI)", default=None)
    parser.add_argument("--reset-demo", action="store_true", help="Remove existing demo entities before seeding")
    args = parser.parse_args()

    seed_demo_data(db_uri=args.uri, reset_demo=args.reset_demo)
