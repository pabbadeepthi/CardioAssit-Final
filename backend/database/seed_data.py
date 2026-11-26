import os
import uuid
import datetime
from werkzeug.security import generate_password_hash
from database.db import (
    get_users_collection,
    get_patients_collection,
    get_assessments_collection,
    get_reports_collection,
    get_followups_collection
)

UPLOAD_FOLDER = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'uploads')
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

def generate_pdf_report(filepath, hospital_name, title, patient_name, patient_age, patient_gender, doctor_name, vitals_dict, notes):
    """Generates a realistic clinical lab report PDF using PyMuPDF (fitz) or fallback."""
    try:
        import fitz  # PyMuPDF
        doc = fitz.open()
        page = doc.new_page(width=595, height=842) # A4 size
        
        # Color palette
        crimson = (0.85, 0.12, 0.22)
        charcoal = (0.18, 0.14, 0.15)
        muted = (0.42, 0.35, 0.37)
        light_bg = (0.97, 0.95, 0.94)
        border_col = (0.88, 0.82, 0.78)
        
        # Header banner
        page.draw_rect(fitz.Rect(30, 30, 565, 85), color=None, fill=light_bg)
        page.draw_rect(fitz.Rect(30, 30, 36, 85), color=None, fill=crimson)
        page.insert_text(fitz.Point(48, 55), hospital_name.upper(), fontsize=14, color=crimson, fontname="hebo")
        page.insert_text(fitz.Point(48, 72), "DEPARTMENT OF CARDIOVASCULAR MEDICINE & CLINICAL PATHOLOGY", fontsize=8, color=muted, fontname="helv")
        
        # Report Title
        page.insert_text(fitz.Point(30, 115), title, fontsize=16, color=charcoal, fontname="hebo")
        page.insert_text(fitz.Point(30, 130), f"Report Date: {datetime.datetime.utcnow().strftime('%d %B %Y')}   |   Status: FINAL VERIFIED", fontsize=9, color=muted, fontname="helv")
        
        # Patient Info Box
        page.draw_rect(fitz.Rect(30, 145, 565, 215), color=border_col, fill=(1, 1, 1), width=1)
        page.insert_text(fitz.Point(45, 168), f"Patient Name: {patient_name}", fontsize=10, color=charcoal, fontname="hebo")
        page.insert_text(fitz.Point(45, 185), f"Age / Gender: {patient_age} yrs / {patient_gender}", fontsize=10, color=charcoal, fontname="helv")
        page.insert_text(fitz.Point(45, 202), f"Referred By: {doctor_name}", fontsize=10, color=charcoal, fontname="helv")
        
        page.insert_text(fitz.Point(340, 168), f"Patient ID: CA-{uuid.uuid4().hex[:6].upper()}", fontsize=10, color=charcoal, fontname="helv")
        page.insert_text(fitz.Point(340, 185), "Sample Type: Whole Blood / Fasting Serum", fontsize=10, color=charcoal, fontname="helv")
        page.insert_text(fitz.Point(340, 202), f"Collection: {datetime.date.today().strftime('%Y-%m-%d')} 08:30 AM", fontsize=10, color=charcoal, fontname="helv")
        
        # Test Results Header
        page.draw_rect(fitz.Rect(30, 235, 565, 260), color=None, fill=crimson)
        page.insert_text(fitz.Point(45, 252), "INVESTIGATION / PARAMETER", fontsize=9, color=(1, 1, 1), fontname="hebo")
        page.insert_text(fitz.Point(260, 252), "OBSERVED VALUE", fontsize=9, color=(1, 1, 1), fontname="hebo")
        page.insert_text(fitz.Point(380, 252), "REFERENCE RANGE", fontsize=9, color=(1, 1, 1), fontname="hebo")
        page.insert_text(fitz.Point(500, 252), "INTERPRETATION", fontsize=9, color=(1, 1, 1), fontname="hebo")
        
        # Rows
        y = 280
        test_rows = [
            ("Blood Pressure (B.P.)", vitals_dict.get('bp', '120/80 mmHg'), "90/60 - 120/80 mmHg", vitals_dict.get('bp_tier', 'Normal')),
            ("Total Serum Cholesterol", f"{vitals_dict.get('cholesterol_val', '185')} mg/dL", "< 200 mg/dL", vitals_dict.get('chol_tier', 'Desirable')),
            ("Fasting Blood Sugar (FBS)", f"{vitals_dict.get('glucose_val', '95')} mg/dL", "70 - 99 mg/dL", vitals_dict.get('glucose_tier', 'Normal')),
            ("Resting Heart Rate (Pulse)", f"{vitals_dict.get('pulse_val', '72')} bpm", "60 - 100 bpm", "Normal Rhythm"),
            ("Serum Triglycerides", f"{vitals_dict.get('triglycerides', '140')} mg/dL", "< 150 mg/dL", "Normal"),
            ("HDL Cholesterol (Good)", f"{vitals_dict.get('hdl', '52')} mg/dL", "> 40 mg/dL", "Optimal"),
            ("LDL Cholesterol (Calculated)", f"{vitals_dict.get('ldl', '110')} mg/dL", "< 100 mg/dL", vitals_dict.get('ldl_tier', 'Desirable'))
        ]
        
        for idx, (param, val, ref, interp) in enumerate(test_rows):
            row_bg = (0.98, 0.98, 0.98) if idx % 2 == 1 else (1, 1, 1)
            page.draw_rect(fitz.Rect(30, y - 14, 565, y + 12), color=None, fill=row_bg)
            page.insert_text(fitz.Point(45, y), param, fontsize=9, color=charcoal, fontname="hebo")
            page.insert_text(fitz.Point(260, y), val, fontsize=9, color=crimson, fontname="hebo")
            page.insert_text(fitz.Point(380, y), ref, fontsize=9, color=muted, fontname="helv")
            page.insert_text(fitz.Point(500, y), interp, fontsize=9, color=charcoal, fontname="helv")
            page.draw_line(fitz.Point(30, y + 12), fitz.Point(565, y + 12), color=border_col, width=0.5)
            y += 26
            
        # Remarks Box
        y += 20
        page.draw_rect(fitz.Rect(30, y, 565, y + 70), color=border_col, fill=light_bg, width=1)
        page.insert_text(fitz.Point(45, y + 20), "CLINICAL PATHOLOGIST REMARKS & NOTES:", fontsize=9, color=charcoal, fontname="hebo")
        page.insert_text(fitz.Point(45, y + 38), notes[:100], fontsize=8.5, color=muted, fontname="helv")
        if len(notes) > 100:
            page.insert_text(fitz.Point(45, y + 52), notes[100:200], fontsize=8.5, color=muted, fontname="helv")
            
        # Footer
        page.insert_text(fitz.Point(45, 780), "Electronically authenticated by Dr. S. K. Mehta, MD (Pathology).", fontsize=8, color=muted, fontname="helv")
        page.insert_text(fitz.Point(45, 794), "CardioAssist Integrated Laboratory Network • Results for Clinical Decision Support Only", fontsize=7.5, color=muted, fontname="helv")
        page.draw_line(fitz.Point(30, 804), fitz.Point(565, 804), color=crimson, width=1)
        
        doc.save(filepath)
        doc.close()
        return True
    except Exception as e:
        print(f"PyMuPDF generation failed: {e}. Writing plain text fallback.")
        with open(filepath, 'w') as f:
            f.write(f"=== {hospital_name} ===\n{title}\nPatient: {patient_name}\n"
                    f"Blood Pressure: {vitals_dict.get('bp', '120/80')}\n"
                    f"Total Cholesterol: {vitals_dict.get('cholesterol_val', '185')} mg/dl\n"
                    f"Blood Sugar: {vitals_dict.get('glucose_val', '95')} mg/dl\n"
                    f"Pulse: {vitals_dict.get('pulse_val', '72')} bpm\n"
                    f"Notes: {notes}\n")
        return False

def seed_all():
    """Seeds doctors, enriched patient data, longitudinal assessments, follow-ups, and PDF reports."""
    users_col = get_users_collection()
    patients_col = get_patients_collection()
    assessments_col = get_assessments_collection()
    reports_col = get_reports_collection()
    followups_col = get_followups_collection()
    
    if users_col is None:
        print("Database not connected. Aborting seed.")
        return {"success": False, "message": "Database not connected"}
        
    print("Starting CardioAssist comprehensive database seeding...")
    
    # -------------------------------------------------------------
    # 1. SEED DOCTORS
    # -------------------------------------------------------------
    doctors_data = [
        {
            "name": "Dr. Sharma",
            "email": "dr.sharma@cardioassist.com",
            "password": "sharma123",
            "specialty": "Chief Cardiologist & Interventional Specialist"
        },
        {
            "name": "Dr. Rajesh Menon",
            "email": "dr.menon@cardioassist.com",
            "password": "menon123",
            "specialty": "Senior Interventional Cardiologist"
        },
        {
            "name": "Dr. Ananya Iyer",
            "email": "dr.iyer@cardioassist.com",
            "password": "iyer123",
            "specialty": "Preventive Cardiologist & Lifestyle Heart Care"
        },
        {
            "name": "Dr. Vikramaditya Rao",
            "email": "dr.rao@cardioassist.com",
            "password": "rao123",
            "specialty": "Cardiac Electrophysiologist & Arrhythmia Specialist"
        },
        {
            "name": "Dr. Sneha Kulkarni",
            "email": "dr.kulkarni@cardioassist.com",
            "password": "kulkarni123",
            "specialty": "Heart Failure & Advanced Echocardiography Specialist"
        },
        {
            "name": "Dr. Amitav Banerjee",
            "email": "dr.banerjee@cardioassist.com",
            "password": "banerjee123",
            "specialty": "Non-Invasive Cardiologist & Cardiac Rehabilitation"
        }
    ]
    
    doctor_map = {}
    for d in doctors_data:
        existing = users_col.find_one({"email": d["email"]})
        if not existing:
            doc_id = str(uuid.uuid4())
            user_doc = {
                "_id": doc_id,
                "name": d["name"],
                "email": d["email"],
                "password": generate_password_hash(d["password"]),
                "role": "doctor",
                "specialty": d["specialty"],
                "created_at": datetime.datetime.utcnow()
            }
            users_col.insert_one(user_doc)
            doctor_map[d["name"]] = user_doc
            print(f"Created doctor: {d['name']} ({d['email']})")
        else:
            doctor_map[d["name"]] = existing
            # Ensure specialty is updated
            users_col.update_one({"_id": existing["_id"]}, {"$set": {"specialty": d["specialty"]}})
            
    users_col.update_one({"email": "drsharma@gmail.com"}, {"$set": {"specialty": "Consultant Cardiologist and Heart Specialist"}})
            
    # -------------------------------------------------------------
    # 2. SEED PATIENTS
    # -------------------------------------------------------------
    patients_data = [
        {
            "name": "Ramesh Patel",
            "email": "ramesh@example.com",
            "password": "password123",
            "age": 58,
            "gender": "Male",
            "phone": "+91 98201 44521",
            "doctor": doctor_map.get("Dr. Sharma"),
            "riskLevel": "High",
            "riskScore": 76,
            "priority": "High Priority",
            "clinicalNotes": "Stage 2 hypertension and elevated LDL. Initiated Telmisartan 40mg and Atorvastatin 20mg. Advised low-sodium Mediterranean diet, home BP tracking twice daily, and 4-week follow-up lipid profile.",
            "doctorReview": "Reviewed",
            "vitals": {"bp": "152/94", "heartRate": "82", "cholesterol": "High", "bloodSugar": "High"}
        },
        {
            "name": "Priya Sharma",
            "email": "priya@example.com",
            "password": "password123",
            "age": 46,
            "gender": "Female",
            "phone": "+91 99104 33219",
            "doctor": doctor_map.get("Dr. Ananya Iyer"),
            "riskLevel": "Moderate",
            "riskScore": 48,
            "priority": "Medium Priority",
            "clinicalNotes": "Borderline fasting glucose and mild dyslipidemia. Advised 30 mins brisk walking 5 days/week, strict dietary sugar restriction. Scheduled follow-up in 4 weeks.",
            "doctorReview": "Reviewed",
            "vitals": {"bp": "134/86", "heartRate": "76", "cholesterol": "Borderline", "bloodSugar": "Borderline"}
        },
        {
            "name": "Kavita Nair",
            "email": "kavita@example.com",
            "password": "password123",
            "age": 36,
            "gender": "Female",
            "phone": "+91 97412 88901",
            "doctor": doctor_map.get("Dr. Rajesh Menon"),
            "riskLevel": "Low",
            "riskScore": 18,
            "priority": "Normal Priority",
            "clinicalNotes": "Routine preventive checkup. Normotensive, normal lipid profile, excellent functional capacity. Continue active lifestyle and re-evaluate annually.",
            "doctorReview": "Completed",
            "vitals": {"bp": "118/76", "heartRate": "68", "cholesterol": "Normal", "bloodSugar": "Normal"}
        },
        {
            "name": "Suresh Kumar",
            "email": "suresh@example.com",
            "password": "password123",
            "age": 64,
            "gender": "Male",
            "phone": "+91 94481 22340",
            "doctor": doctor_map.get("Dr. Vikramaditya Rao"),
            "riskLevel": "High",
            "riskScore": 84,
            "priority": "High Priority",
            "clinicalNotes": "Exertional angina and palpitations. Holter monitoring ordered to evaluate premature atrial complexes. Titrated Metoprolol succinate to 50mg daily.",
            "doctorReview": "Reviewed",
            "vitals": {"bp": "158/98", "heartRate": "88", "cholesterol": "High", "bloodSugar": "Borderline"}
        },
        {
            "name": "Meera Joshi",
            "email": "meera@example.com",
            "password": "password123",
            "age": 52,
            "gender": "Female",
            "phone": "+91 98334 67120",
            "doctor": doctor_map.get("Dr. Sneha Kulkarni"),
            "riskLevel": "Moderate",
            "riskScore": 42,
            "priority": "Medium Priority",
            "clinicalNotes": "Mild borderline blood pressure readings during office visits. White-coat effect suspected. 24-hr ambulatory BP monitoring scheduled.",
            "doctorReview": "Pending",
            "vitals": {"bp": "130/84", "heartRate": "74", "cholesterol": "Normal", "bloodSugar": "Normal"}
        },
        {
            "name": "Ramesh Kumar",
            "email": "ramesh@gmail.com",
            "password": "password123",
            "age": 52,
            "gender": "Male",
            "phone": "+91 98111 23456",
            "doctor": doctor_map.get("Dr. Sharma"),
            "riskLevel": "High",
            "riskScore": 72,
            "priority": "High Priority",
            "clinicalNotes": "Stage 1 essential hypertension with elevated ApoB and borderline fasting glucose. Started on Telmisartan 20mg and lifestyle modifications. Review in 4 weeks.",
            "doctorReview": "Reviewed",
            "vitals": {"bp": "146/92", "heartRate": "80", "cholesterol": "High", "bloodSugar": "Borderline"}
        },
        {
            "name": "Priya Jaiswal",
            "email": "priya@gmail.com",
            "password": "password123",
            "age": 44,
            "gender": "Female",
            "phone": "+91 98222 34567",
            "doctor": doctor_map.get("Dr. Ananya Iyer"),
            "riskLevel": "Moderate",
            "riskScore": 46,
            "priority": "Medium Priority",
            "clinicalNotes": "Mild sinus tachycardia and borderline LDL. Advised regular cardiovascular aerobic exercise (150 mins/week) and reduction of saturated fat intake.",
            "doctorReview": "Reviewed",
            "vitals": {"bp": "132/84", "heartRate": "78", "cholesterol": "Borderline", "bloodSugar": "Normal"}
        },
        {
            "name": "Kavita Patel",
            "email": "kavita@gmail.com",
            "password": "password123",
            "age": 39,
            "gender": "Female",
            "phone": "+91 98333 45678",
            "doctor": doctor_map.get("Dr. Sneha Kulkarni"),
            "riskLevel": "Low",
            "riskScore": 16,
            "priority": "Normal Priority",
            "clinicalNotes": "Asymptomatic executive checkup. Normal ECG, non-diabetic, optimal lipid levels. Encouraged to maintain current fitness routine.",
            "doctorReview": "Completed",
            "vitals": {"bp": "116/74", "heartRate": "66", "cholesterol": "Normal", "bloodSugar": "Normal"}
        },
        {
            "name": "Vikram Singh",
            "email": "vikram@gmail.com",
            "password": "password123",
            "age": 61,
            "gender": "Male",
            "phone": "+91 98444 56789",
            "doctor": doctor_map.get("Dr. Rajesh Menon"),
            "riskLevel": "High",
            "riskScore": 88,
            "priority": "High Priority",
            "clinicalNotes": "Exertional dyspnea (NYHA Class II) and long-standing hypertension. T-wave inversions in anterolateral leads. Coronary angiography scheduled.",
            "doctorReview": "Reviewed",
            "vitals": {"bp": "164/102", "heartRate": "92", "cholesterol": "High", "bloodSugar": "High"}
        },
        {
            "name": "Leela Desai",
            "email": "leela@gmail.com",
            "password": "password123",
            "age": 49,
            "gender": "Female",
            "phone": "+91 98555 67890",
            "doctor": doctor_map.get("Dr. Amitav Banerjee"),
            "riskLevel": "Moderate",
            "riskScore": 51,
            "priority": "Medium Priority",
            "clinicalNotes": "Post-menopausal onset hypertension and elevated BMI (27.4). Commenced low-dose ACE inhibitor and cardiac rehabilitation exercise regimen.",
            "doctorReview": "Reviewed",
            "vitals": {"bp": "138/88", "heartRate": "76", "cholesterol": "Borderline", "bloodSugar": "Borderline"}
        }
    ]
    
    patient_map = {}
    for p in patients_data:
        existing = users_col.find_one({"email": p["email"]})
        doc_info = p.get("doctor") or {}
        
        if not existing:
            p_id = str(uuid.uuid4())
            user_doc = {
                "_id": p_id,
                "name": p["name"],
                "email": p["email"],
                "password": generate_password_hash(p["password"]),
                "role": "patient",
                "created_at": datetime.datetime.utcnow() - datetime.timedelta(days=90)
            }
            users_col.insert_one(user_doc)
            print(f"Created patient user: {p['name']} ({p['email']})")
        else:
            p_id = str(existing["_id"])
            
        pat_doc = {
            "_id": p_id,
            "name": p["name"],
            "email": p["email"],
            "age": p["age"],
            "gender": p["gender"],
            "phone": p["phone"],
            "doctor_id": str(doc_info.get("_id", "")),
            "doctor_name": doc_info.get("name", "Doctor"),
            "doctor_specialty": doc_info.get("specialty", "Cardiologist"),
            "doctor_email": doc_info.get("email", ""),
            "riskLevel": p["riskLevel"],
            "riskScore": p["riskScore"],
            "priority": p["priority"],
            "clinicalNotes": p["clinicalNotes"],
            "doctorReview": p["doctorReview"],
            "last_assessment_date": datetime.datetime.utcnow() - datetime.timedelta(days=2)
        }
        
        if patients_col is not None:
            patients_col.update_one({"_id": p_id}, {"$set": pat_doc}, upsert=True)
            
        patient_map[p["name"]] = pat_doc
        
    # -------------------------------------------------------------
    # 3. SEED LONGITUDINAL ASSESSMENTS
    # -------------------------------------------------------------
    if assessments_col is not None:
        # Check if assessments exist already for Ramesh
        ramesh_id = patient_map["Ramesh Patel"]["_id"]
        if assessments_col.count_documents({"patient_id": ramesh_id}) == 0:
            print("Seeding longitudinal assessments for patients...")
            sample_assessments = [
                # Ramesh (High Risk trend)
                {
                    "patient_id": ramesh_id,
                    "date": datetime.datetime.utcnow() - datetime.timedelta(days=90),
                    "riskScore": 82,
                    "riskLevel": "High",
                    "probability": 0.82,
                    "priority": "High Priority",
                    "shap_factors": [
                        {"factor": "Systolic BP", "contribution": 0.38, "level": "Increases Risk (+0.38)", "direction": "increases risk"},
                        {"factor": "Age", "contribution": 0.24, "level": "Increases Risk (+0.24)", "direction": "increases risk"},
                        {"factor": "Cholesterol", "contribution": 0.21, "level": "Increases Risk (+0.21)", "direction": "increases risk"},
                        {"factor": "Glucose", "contribution": 0.18, "level": "Increases Risk (+0.18)", "direction": "increases risk"},
                        {"factor": "Active", "contribution": -0.05, "level": "Protective / Lowers (-0.05)", "direction": "decreases risk"}
                    ],
                    "concerns": ["Elevated blood pressure (hypertension stage 2 range) requires clinical review.", "Cholesterol levels are significantly elevated."],
                    "ml_features": {"age": 58, "gender": 1, "height": 172, "weight": 84, "systolic_bp": 160, "diastolic_bp": 98, "cholesterol": 3, "glucose": 3, "smoke": 1, "alco": 0, "active": 0}
                },
                {
                    "patient_id": ramesh_id,
                    "date": datetime.datetime.utcnow() - datetime.timedelta(days=35),
                    "riskScore": 79,
                    "riskLevel": "High",
                    "probability": 0.79,
                    "priority": "High Priority",
                    "shap_factors": [
                        {"factor": "Systolic BP", "contribution": 0.34, "level": "Increases Risk (+0.34)", "direction": "increases risk"},
                        {"factor": "Age", "contribution": 0.24, "level": "Increases Risk (+0.24)", "direction": "increases risk"},
                        {"factor": "Cholesterol", "contribution": 0.19, "level": "Increases Risk (+0.19)", "direction": "increases risk"},
                        {"factor": "Glucose", "contribution": 0.15, "level": "Increases Risk (+0.15)", "direction": "increases risk"}
                    ],
                    "concerns": ["Elevated blood pressure (hypertension stage 2 range) requires clinical review."],
                    "ml_features": {"age": 58, "gender": 1, "height": 172, "weight": 82, "systolic_bp": 154, "diastolic_bp": 95, "cholesterol": 3, "glucose": 2, "smoke": 0, "alco": 0, "active": 0}
                },
                {
                    "patient_id": ramesh_id,
                    "date": datetime.datetime.utcnow() - datetime.timedelta(days=2),
                    "riskScore": 76,
                    "riskLevel": "High",
                    "probability": 0.76,
                    "priority": "High Priority",
                    "shap_factors": [
                        {"factor": "Systolic BP", "contribution": 0.31, "level": "Increases Risk (+0.31)", "direction": "increases risk"},
                        {"factor": "Age", "contribution": 0.24, "level": "Increases Risk (+0.24)", "direction": "increases risk"},
                        {"factor": "Cholesterol", "contribution": 0.17, "level": "Increases Risk (+0.17)", "direction": "increases risk"},
                        {"factor": "Active", "contribution": -0.08, "level": "Protective / Lowers (-0.08)", "direction": "decreases risk"}
                    ],
                    "concerns": ["Blood pressure is elevated (hypertension stage 1 range)."],
                    "ml_features": {"age": 58, "gender": 1, "height": 172, "weight": 81, "systolic_bp": 150, "diastolic_bp": 92, "cholesterol": 2, "glucose": 2, "smoke": 0, "alco": 0, "active": 1}
                },
                # Priya (Moderate trend)
                {
                    "patient_id": patient_map["Priya Sharma"]["_id"],
                    "date": datetime.datetime.utcnow() - datetime.timedelta(days=60),
                    "riskScore": 54,
                    "riskLevel": "Moderate",
                    "probability": 0.54,
                    "priority": "Medium Priority",
                    "shap_factors": [
                        {"factor": "Cholesterol", "contribution": 0.22, "level": "Increases Risk (+0.22)", "direction": "increases risk"},
                        {"factor": "Glucose", "contribution": 0.16, "level": "Increases Risk (+0.16)", "direction": "increases risk"},
                        {"factor": "Systolic BP", "contribution": 0.14, "level": "Increases Risk (+0.14)", "direction": "increases risk"}
                    ],
                    "concerns": ["Blood pressure is elevated (hypertension stage 1 range)."],
                    "ml_features": {"age": 46, "gender": 0, "height": 162, "weight": 68, "systolic_bp": 138, "diastolic_bp": 88, "cholesterol": 2, "glucose": 2, "smoke": 0, "alco": 0, "active": 0}
                },
                {
                    "patient_id": patient_map["Priya Sharma"]["_id"],
                    "date": datetime.datetime.utcnow() - datetime.timedelta(days=3),
                    "riskScore": 48,
                    "riskLevel": "Moderate",
                    "probability": 0.48,
                    "priority": "Medium Priority",
                    "shap_factors": [
                        {"factor": "Cholesterol", "contribution": 0.18, "level": "Increases Risk (+0.18)", "direction": "increases risk"},
                        {"factor": "Active", "contribution": -0.12, "level": "Protective / Lowers (-0.12)", "direction": "decreases risk"},
                        {"factor": "Systolic BP", "contribution": 0.11, "level": "Increases Risk (+0.11)", "direction": "increases risk"}
                    ],
                    "concerns": ["Blood pressure is elevated (hypertension stage 1 range)."],
                    "ml_features": {"age": 46, "gender": 0, "height": 162, "weight": 66, "systolic_bp": 134, "diastolic_bp": 86, "cholesterol": 2, "glucose": 2, "smoke": 0, "alco": 0, "active": 1}
                },
                # Kavita (Low risk trend)
                {
                    "patient_id": patient_map["Kavita Nair"]["_id"],
                    "date": datetime.datetime.utcnow() - datetime.timedelta(days=120),
                    "riskScore": 22,
                    "riskLevel": "Low",
                    "probability": 0.22,
                    "priority": "Normal Priority",
                    "shap_factors": [
                        {"factor": "Active", "contribution": -0.18, "level": "Protective / Lowers (-0.18)", "direction": "decreases risk"},
                        {"factor": "Systolic BP", "contribution": -0.12, "level": "Protective / Lowers (-0.12)", "direction": "decreases risk"}
                    ],
                    "concerns": [],
                    "ml_features": {"age": 36, "gender": 0, "height": 165, "weight": 58, "systolic_bp": 120, "diastolic_bp": 78, "cholesterol": 1, "glucose": 1, "smoke": 0, "alco": 0, "active": 1}
                },
                {
                    "patient_id": patient_map["Kavita Nair"]["_id"],
                    "date": datetime.datetime.utcnow() - datetime.timedelta(days=10),
                    "riskScore": 18,
                    "riskLevel": "Low",
                    "probability": 0.18,
                    "priority": "Normal Priority",
                    "shap_factors": [
                        {"factor": "Active", "contribution": -0.21, "level": "Protective / Lowers (-0.21)", "direction": "decreases risk"},
                        {"factor": "Age", "contribution": -0.15, "level": "Protective / Lowers (-0.15)", "direction": "decreases risk"}
                    ],
                    "concerns": [],
                    "ml_features": {"age": 36, "gender": 0, "height": 165, "weight": 57, "systolic_bp": 118, "diastolic_bp": 76, "cholesterol": 1, "glucose": 1, "smoke": 0, "alco": 0, "active": 1}
                },
                # Suresh (High risk)
                {
                    "patient_id": patient_map["Suresh Kumar"]["_id"],
                    "date": datetime.datetime.utcnow() - datetime.timedelta(days=5),
                    "riskScore": 84,
                    "riskLevel": "High",
                    "probability": 0.84,
                    "priority": "High Priority",
                    "shap_factors": [
                        {"factor": "Age", "contribution": 0.32, "level": "Increases Risk (+0.32)", "direction": "increases risk"},
                        {"factor": "Systolic BP", "contribution": 0.30, "level": "Increases Risk (+0.30)", "direction": "increases risk"},
                        {"factor": "Cholesterol", "contribution": 0.25, "level": "Increases Risk (+0.25)", "direction": "increases risk"}
                    ],
                    "concerns": ["Patient reports chest discomfort - immediate review recommended.", "Patient reports palpitations."],
                    "ml_features": {"age": 64, "gender": 1, "height": 168, "weight": 79, "systolic_bp": 158, "diastolic_bp": 98, "cholesterol": 3, "glucose": 2, "smoke": 0, "alco": 0, "active": 0}
                },
                # Meera (Moderate)
                {
                    "patient_id": patient_map["Meera Joshi"]["_id"],
                    "date": datetime.datetime.utcnow() - datetime.timedelta(days=14),
                    "riskScore": 42,
                    "riskLevel": "Moderate",
                    "probability": 0.42,
                    "priority": "Medium Priority",
                    "shap_factors": [
                        {"factor": "Systolic BP", "contribution": 0.16, "level": "Increases Risk (+0.16)", "direction": "increases risk"},
                        {"factor": "Age", "contribution": 0.14, "level": "Increases Risk (+0.14)", "direction": "increases risk"}
                    ],
                    "concerns": ["Blood pressure is elevated (hypertension stage 1 range)."],
                    "ml_features": {"age": 52, "gender": 0, "height": 158, "weight": 64, "systolic_bp": 130, "diastolic_bp": 84, "cholesterol": 1, "glucose": 1, "smoke": 0, "alco": 0, "active": 1}
                },
                # Ramesh Kumar (High)
                {
                    "patient_id": patient_map["Ramesh Kumar"]["_id"],
                    "date": datetime.datetime.utcnow() - datetime.timedelta(days=4),
                    "riskScore": 72,
                    "riskLevel": "High",
                    "probability": 0.72,
                    "priority": "High Priority",
                    "shap_factors": [
                        {"factor": "Systolic BP", "contribution": 0.28, "level": "Increases Risk (+0.28)", "direction": "increases risk"},
                        {"factor": "Cholesterol", "contribution": 0.22, "level": "Increases Risk (+0.22)", "direction": "increases risk"},
                        {"factor": "Age", "contribution": 0.19, "level": "Increases Risk (+0.19)", "direction": "increases risk"}
                    ],
                    "concerns": ["Elevated blood pressure (hypertension stage 1 range).", "Cholesterol levels are significantly elevated."],
                    "ml_features": {"age": 52, "gender": 1, "height": 170, "weight": 78, "systolic_bp": 146, "diastolic_bp": 92, "cholesterol": 3, "glucose": 2, "smoke": 0, "alco": 0, "active": 1}
                },
                # Priya Jaiswal (Moderate)
                {
                    "patient_id": patient_map["Priya Jaiswal"]["_id"],
                    "date": datetime.datetime.utcnow() - datetime.timedelta(days=8),
                    "riskScore": 46,
                    "riskLevel": "Moderate",
                    "probability": 0.46,
                    "priority": "Medium Priority",
                    "shap_factors": [
                        {"factor": "Cholesterol", "contribution": 0.16, "level": "Increases Risk (+0.16)", "direction": "increases risk"},
                        {"factor": "Systolic BP", "contribution": 0.12, "level": "Increases Risk (+0.12)", "direction": "increases risk"}
                    ],
                    "concerns": ["Blood pressure is elevated (hypertension stage 1 range)."],
                    "ml_features": {"age": 44, "gender": 0, "height": 160, "weight": 63, "systolic_bp": 132, "diastolic_bp": 84, "cholesterol": 2, "glucose": 1, "smoke": 0, "alco": 0, "active": 1}
                },
                # Kavita Patel (Low)
                {
                    "patient_id": patient_map["Kavita Patel"]["_id"],
                    "date": datetime.datetime.utcnow() - datetime.timedelta(days=15),
                    "riskScore": 16,
                    "riskLevel": "Low",
                    "probability": 0.16,
                    "priority": "Normal Priority",
                    "shap_factors": [
                        {"factor": "Active", "contribution": -0.22, "level": "Protective / Lowers (-0.22)", "direction": "decreases risk"},
                        {"factor": "Age", "contribution": -0.16, "level": "Protective / Lowers (-0.16)", "direction": "decreases risk"}
                    ],
                    "concerns": [],
                    "ml_features": {"age": 39, "gender": 0, "height": 164, "weight": 56, "systolic_bp": 116, "diastolic_bp": 74, "cholesterol": 1, "glucose": 1, "smoke": 0, "alco": 0, "active": 1}
                },
                # Vikram Singh (High)
                {
                    "patient_id": patient_map["Vikram Singh"]["_id"],
                    "date": datetime.datetime.utcnow() - datetime.timedelta(days=2),
                    "riskScore": 88,
                    "riskLevel": "High",
                    "probability": 0.88,
                    "priority": "High Priority",
                    "shap_factors": [
                        {"factor": "Systolic BP", "contribution": 0.35, "level": "Increases Risk (+0.35)", "direction": "increases risk"},
                        {"factor": "Age", "contribution": 0.28, "level": "Increases Risk (+0.28)", "direction": "increases risk"},
                        {"factor": "Cholesterol", "contribution": 0.26, "level": "Increases Risk (+0.26)", "direction": "increases risk"}
                    ],
                    "concerns": ["Patient reports shortness of breath.", "Elevated blood pressure (hypertension stage 2 range) requires clinical review."],
                    "ml_features": {"age": 61, "gender": 1, "height": 174, "weight": 86, "systolic_bp": 164, "diastolic_bp": 102, "cholesterol": 3, "glucose": 3, "smoke": 1, "alco": 0, "active": 0}
                },
                # Leela Desai (Moderate)
                {
                    "patient_id": patient_map["Leela Desai"]["_id"],
                    "date": datetime.datetime.utcnow() - datetime.timedelta(days=9),
                    "riskScore": 51,
                    "riskLevel": "Moderate",
                    "probability": 0.51,
                    "priority": "Medium Priority",
                    "shap_factors": [
                        {"factor": "Systolic BP", "contribution": 0.18, "level": "Increases Risk (+0.18)", "direction": "increases risk"},
                        {"factor": "Cholesterol", "contribution": 0.15, "level": "Increases Risk (+0.15)", "direction": "increases risk"}
                    ],
                    "concerns": ["Blood pressure is elevated (hypertension stage 1 range)."],
                    "ml_features": {"age": 49, "gender": 0, "height": 156, "weight": 67, "systolic_bp": 138, "diastolic_bp": 88, "cholesterol": 2, "glucose": 2, "smoke": 0, "alco": 0, "active": 1}
                }
            ]
            for a in sample_assessments:
                a["_id"] = str(uuid.uuid4())
                a["reviewStatus"] = "Reviewed"
                a["doctorReview"] = "Reviewed"
                assessments_col.insert_one(a)
                
    # -------------------------------------------------------------
    # 4. SEED SAMPLE PDF REPORTS IN UPLOADS & MONGODB
    # -------------------------------------------------------------
    if reports_col is not None:
        reports_meta = [
            {
                "patient": patient_map["Priya Sharma"],
                "hospital": "Apollo Diagnostics Heart & Health Care",
                "title": "Comprehensive Fasting Lipid & Metabolic Profile",
                "type": "Lipid Profile",
                "days_ago": 6,
                "filename": "apollo_lipid_priya.pdf",
                "vitals": {
                    "bp": "134/86 mmHg", "bp_tier": "Stage 1 Elevated",
                    "cholesterol_val": "228", "chol_tier": "Borderline High",
                    "glucose_val": "112", "glucose_tier": "Impaired Fasting",
                    "pulse_val": "76", "triglycerides": "165", "hdl": "44", "ldl": "142", "ldl_tier": "Borderline High"
                },
                "extracted": {
                    "bloodPressure": "134/86",
                    "systolic": 134,
                    "diastolic": 86,
                    "cholesterol": "Borderline",
                    "cholesterolValue": 228,
                    "bloodSugar": "Borderline",
                    "bloodSugarValue": 112,
                    "heartRate": 76
                },
                "notes": "Mild mixed dyslipidemia and borderline fasting glucose noted. Lifestyle intervention with low glycemic diet and moderate aerobic exercise advised."
            },
            {
                "patient": patient_map["Ramesh Patel"],
                "hospital": "Max Super Speciality Hospital & Heart Center",
                "title": "Cardiovascular Risk Blood Panel & Vitals Examination",
                "type": "Blood Test",
                "days_ago": 4,
                "filename": "max_cardiac_ramesh.pdf",
                "vitals": {
                    "bp": "152/94 mmHg", "bp_tier": "Stage 2 Hypertension",
                    "cholesterol_val": "254", "chol_tier": "High Risk",
                    "glucose_val": "142", "glucose_tier": "Elevated / Diabetic",
                    "pulse_val": "82", "triglycerides": "210", "hdl": "36", "ldl": "172", "ldl_tier": "High Risk"
                },
                "extracted": {
                    "bloodPressure": "152/94",
                    "systolic": 152,
                    "diastolic": 94,
                    "cholesterol": "High",
                    "cholesterolValue": 254,
                    "bloodSugar": "High",
                    "bloodSugarValue": 142,
                    "heartRate": 82
                },
                "notes": "Persistent Stage 2 hypertension. Atherogenic dyslipidemia pattern with high LDL and elevated triglycerides. Statin therapy and dual antihypertensive medication initiated."
            },
            {
                "patient": patient_map["Kavita Nair"],
                "hospital": "Fortis Memorial Research Institute",
                "title": "Annual Executive Health Checkup & Resting ECG",
                "type": "General Health Checkup",
                "days_ago": 12,
                "filename": "fortis_ecg_kavita.pdf",
                "vitals": {
                    "bp": "118/76 mmHg", "bp_tier": "Optimal",
                    "cholesterol_val": "178", "chol_tier": "Desirable",
                    "glucose_val": "88", "glucose_tier": "Normal",
                    "pulse_val": "68", "triglycerides": "115", "hdl": "58", "ldl": "92", "ldl_tier": "Optimal"
                },
                "extracted": {
                    "bloodPressure": "118/76",
                    "systolic": 118,
                    "diastolic": 76,
                    "cholesterol": "Normal",
                    "cholesterolValue": 178,
                    "bloodSugar": "Normal",
                    "bloodSugarValue": 88,
                    "heartRate": 68
                },
                "notes": "All biochemical parameters within normal limits. 12-lead ECG demonstrates normal sinus rhythm with normal axis and intervals. Low estimated cardiovascular risk."
            },
            {
                "patient": patient_map["Suresh Kumar"],
                "hospital": "AIIMS Cardiology Diagnostic Laboratory",
                "title": "Pre-Intervention Lipid Panel & Hemodynamic Evaluation",
                "type": "Blood Test",
                "days_ago": 8,
                "filename": "aiims_stress_suresh.pdf",
                "vitals": {
                    "bp": "158/98 mmHg", "bp_tier": "Stage 2 Severe",
                    "cholesterol_val": "246", "chol_tier": "High Risk",
                    "glucose_val": "118", "glucose_tier": "Impaired Fasting",
                    "pulse_val": "88", "triglycerides": "185", "hdl": "38", "ldl": "164", "ldl_tier": "High Risk"
                },
                "extracted": {
                    "bloodPressure": "158/98",
                    "systolic": 158,
                    "diastolic": 98,
                    "cholesterol": "High",
                    "cholesterolValue": 246,
                    "bloodSugar": "Borderline",
                    "bloodSugarValue": 118,
                    "heartRate": 88
                },
                "notes": "Severe systemic hypertension with resting tachycardia. Correlate clinically with reported exertional chest tightness. Further non-invasive stress testing indicated."
            },
            {
                "patient": patient_map["Meera Joshi"],
                "hospital": "Narayana Hrudayalaya Cardiac Care",
                "title": "Fasting Lipid Profile & Vitals Assessment",
                "type": "Lipid Profile",
                "days_ago": 15,
                "filename": "narayana_vitals_meera.pdf",
                "vitals": {
                    "bp": "130/84 mmHg", "bp_tier": "Stage 1 Elevated",
                    "cholesterol_val": "194", "chol_tier": "Desirable",
                    "glucose_val": "94", "glucose_tier": "Normal",
                    "pulse_val": "74", "triglycerides": "132", "hdl": "48", "ldl": "114", "ldl_tier": "Near Optimal"
                },
                "extracted": {
                    "bloodPressure": "130/84",
                    "systolic": 130,
                    "diastolic": 84,
                    "cholesterol": "Normal",
                    "cholesterolValue": 194,
                    "bloodSugar": "Normal",
                    "bloodSugarValue": 94,
                    "heartRate": 74
                },
                "notes": "Borderline systolic pressure. Normal fasting blood sugar and lipid levels. 24-hour ambulatory BP monitoring recommended to differentiate white-coat effect."
            },
            {
                "patient": patient_map["Ramesh Kumar"],
                "hospital": "Indraprastha Apollo Cardiovascular Diagnostic Lab",
                "title": "Comprehensive Lipid Profile & Vitals Assessment",
                "type": "Lipid Profile",
                "days_ago": 7,
                "filename": "apollo_ramesh_kumar.pdf",
                "vitals": {
                    "bp": "146/92 mmHg", "bp_tier": "Stage 1 Elevated",
                    "cholesterol_val": "236", "chol_tier": "High Risk",
                    "glucose_val": "114", "glucose_tier": "Impaired Fasting",
                    "pulse_val": "80", "triglycerides": "178", "hdl": "41", "ldl": "154", "ldl_tier": "High Risk"
                },
                "extracted": {
                    "bloodPressure": "146/92",
                    "systolic": 146,
                    "diastolic": 92,
                    "cholesterol": "High",
                    "cholesterolValue": 236,
                    "bloodSugar": "Borderline",
                    "bloodSugarValue": 114,
                    "heartRate": 80
                },
                "notes": "Elevated diastolic and systolic pressures consistent with Stage 1 hypertension. High LDL cholesterol. Statin and antihypertensive therapy recommended."
            },
            {
                "patient": patient_map["Priya Jaiswal"],
                "hospital": "Medanta The Medicity Heart Institute",
                "title": "Preventive Cardiology & Lipid Screening Panel",
                "type": "Blood Test",
                "days_ago": 10,
                "filename": "medanta_priya_jaiswal.pdf",
                "vitals": {
                    "bp": "132/84 mmHg", "bp_tier": "Stage 1 Elevated",
                    "cholesterol_val": "218", "chol_tier": "Borderline High",
                    "glucose_val": "98", "glucose_tier": "Normal",
                    "pulse_val": "78", "triglycerides": "145", "hdl": "52", "ldl": "132", "ldl_tier": "Borderline High"
                },
                "extracted": {
                    "bloodPressure": "132/84",
                    "systolic": 132,
                    "diastolic": 84,
                    "cholesterol": "Borderline",
                    "cholesterolValue": 218,
                    "bloodSugar": "Normal",
                    "bloodSugarValue": 98,
                    "heartRate": 78
                },
                "notes": "Borderline total cholesterol with normal fasting glucose. Regular aerobic exercise and dietary adjustments recommended."
            },
            {
                "patient": patient_map["Kavita Patel"],
                "hospital": "Sir Ganga Ram Hospital Cardiology Division",
                "title": "Executive Wellness & Cardiovascular Profile",
                "type": "General Health Checkup",
                "days_ago": 18,
                "filename": "gangaram_kavita_patel.pdf",
                "vitals": {
                    "bp": "116/74 mmHg", "bp_tier": "Optimal",
                    "cholesterol_val": "172", "chol_tier": "Desirable",
                    "glucose_val": "86", "glucose_tier": "Normal",
                    "pulse_val": "66", "triglycerides": "108", "hdl": "62", "ldl": "88", "ldl_tier": "Optimal"
                },
                "extracted": {
                    "bloodPressure": "116/74",
                    "systolic": 116,
                    "diastolic": 74,
                    "cholesterol": "Normal",
                    "cholesterolValue": 172,
                    "bloodSugar": "Normal",
                    "bloodSugarValue": 86,
                    "heartRate": 66
                },
                "notes": "Optimal cardiometabolic parameters. Excellent lipid ratios and healthy resting pulse. Annual follow-up suggested."
            },
            {
                "patient": patient_map["Vikram Singh"],
                "hospital": "Asian Heart Institute & Research Centre",
                "title": "Comprehensive Coronary Evaluation & Vitals Panel",
                "type": "Blood Test",
                "days_ago": 3,
                "filename": "asianheart_vikram_singh.pdf",
                "vitals": {
                    "bp": "164/102 mmHg", "bp_tier": "Stage 2 Severe",
                    "cholesterol_val": "268", "chol_tier": "Very High",
                    "glucose_val": "138", "glucose_tier": "Impaired / Diabetic",
                    "pulse_val": "92", "triglycerides": "230", "hdl": "33", "ldl": "186", "ldl_tier": "Very High"
                },
                "extracted": {
                    "bloodPressure": "164/102",
                    "systolic": 164,
                    "diastolic": 102,
                    "cholesterol": "High",
                    "cholesterolValue": 268,
                    "bloodSugar": "High",
                    "bloodSugarValue": 138,
                    "heartRate": 92
                },
                "notes": "Marked hypertension and high atherogenic risk. Patient reported shortness of breath upon exertion. Recommended urgent clinical review and angiography."
            },
            {
                "patient": patient_map["Leela Desai"],
                "hospital": "Kokilaben Dhirubhai Ambani Hospital",
                "title": "Post-Menopausal Heart Screening & Metabolic Panel",
                "type": "Lipid Profile",
                "days_ago": 11,
                "filename": "kokilaben_leela_desai.pdf",
                "vitals": {
                    "bp": "138/88 mmHg", "bp_tier": "Stage 1 Elevated",
                    "cholesterol_val": "224", "chol_tier": "Borderline High",
                    "glucose_val": "110", "glucose_tier": "Impaired Fasting",
                    "pulse_val": "76", "triglycerides": "160", "hdl": "46", "ldl": "144", "ldl_tier": "Borderline High"
                },
                "extracted": {
                    "bloodPressure": "138/88",
                    "systolic": 138,
                    "diastolic": 88,
                    "cholesterol": "Borderline",
                    "cholesterolValue": 224,
                    "bloodSugar": "Borderline",
                    "bloodSugarValue": 110,
                    "heartRate": 76
                },
                "notes": "Borderline blood pressure and fasting glucose. Recommended Mediterranean dietary modification and low-impact exercise."
            }
        ]
        
        created_reports_manifest = []
        for r in reports_meta:
            pid = r["patient"]["_id"]
            existing_rep = reports_col.find_one({"patient_id": pid, "title": r["title"]})
            stored_filename = existing_rep.get("stored_filename") if existing_rep else f"{uuid.uuid4().hex[:12]}_{r['filename']}"
            file_path = os.path.join(UPLOAD_FOLDER, stored_filename)
            
            # Ensure physical PDF exists on disk
            if not os.path.exists(file_path):
                generate_pdf_report(
                    filepath=file_path,
                    hospital_name=r["hospital"],
                    title=r["title"],
                    patient_name=r["patient"]["name"],
                    patient_age=r["patient"]["age"],
                    patient_gender=r["patient"]["gender"],
                    doctor_name=r["patient"]["doctor_name"],
                    vitals_dict=r["vitals"],
                    notes=r["notes"]
                )
                print(f"Generated physical PDF: {stored_filename}")
                
            if not existing_rep:
                rep_doc = {
                    "_id": str(uuid.uuid4()),
                    "patient_id": pid,
                    "patient_name": r["patient"]["name"],
                    "doctor_id": r["patient"]["doctor_id"],
                    "doctor_name": r["patient"]["doctor_name"],
                    "title": r["title"],
                    "report_type": r["type"],
                    "report_date": datetime.datetime.utcnow() - datetime.timedelta(days=r["days_ago"]),
                    "uploaded_at": datetime.datetime.utcnow() - datetime.timedelta(days=r["days_ago"]),
                    "notes": r["notes"],
                    "filename": r["filename"],
                    "stored_filename": stored_filename,
                    "extracted_values": r["extracted"]
                }
                reports_col.insert_one(rep_doc)
                print(f"Saved medical report in DB: {r['title']} for {r['patient']['name']}")
            else:
                # Update extracted values if needed
                reports_col.update_one(
                    {"_id": existing_rep["_id"]},
                    {"$set": {
                        "stored_filename": stored_filename,
                        "extracted_values": r["extracted"],
                        "doctor_id": r["patient"]["doctor_id"],
                        "doctor_name": r["patient"]["doctor_name"]
                    }}
                )
            created_reports_manifest.append({"title": r["title"], "file": stored_filename, "patient": r["patient"]["name"]})
            
        try:
            import json
            with open(os.path.join(UPLOAD_FOLDER, "manifest.json"), "w") as mf:
                json.dump(created_reports_manifest, mf, indent=2)
        except Exception as e:
            print(f"Could not write manifest: {e}")

    # -------------------------------------------------------------
    # 5. SEED FOLLOW-UP APPOINTMENTS
    # -------------------------------------------------------------
    if followups_col is not None:
        followup_samples = [
            {
                "patient": patient_map["Ramesh Patel"],
                "days_ahead": 5,
                "reason": "Hypertension & Statin Therapy 4-Week Follow-up",
                "notes": "Bring home BP log recorded over the past 2 weeks. Review fasting lipid profile and check for any statin-associated muscle aches.",
                "status": "Scheduled"
            },
            {
                "patient": patient_map["Suresh Kumar"],
                "days_ahead": 3,
                "reason": "Holter Monitor Results & Arrhythmia Consultation",
                "notes": "Evaluate 24-hr Holter rhythm strip for premature complexes. Discuss exercise tolerance and echocardiography schedule.",
                "status": "Scheduled"
            },
            {
                "patient": patient_map["Priya Sharma"],
                "days_ahead": 12,
                "reason": "Lifestyle Modification & Fasting Glucose Review",
                "notes": "Bring repeat HbA1c and fasting blood sugar results. Review aerobic exercise log.",
                "status": "Scheduled"
            },
            {
                "patient": patient_map["Meera Joshi"],
                "days_ahead": 9,
                "reason": "24-hr Ambulatory BP Monitoring (ABPM) Review",
                "notes": "Analyze daytime vs nocturnal dipping blood pressure patterns to evaluate white-coat component.",
                "status": "Scheduled"
            },
            {
                "patient": patient_map["Kavita Nair"],
                "days_ahead": -25, # Past completed
                "reason": "Annual Comprehensive Preventive Health Review",
                "notes": "Normal clinical parameters. Patient confirmed adherence to balanced diet and regular running routine.",
                "status": "Completed"
            },
            {
                "patient": patient_map["Ramesh Kumar"],
                "days_ahead": 6,
                "reason": "Antihypertensive Response & Lipid Panel Review",
                "notes": "Bring 14-day home BP chart. Assess morning blood pressure surge and tolerability of Telmisartan 20mg.",
                "status": "Scheduled"
            },
            {
                "patient": patient_map["Priya Jaiswal"],
                "days_ahead": 14,
                "reason": "Dietary Compliance & Resting ECG Review",
                "notes": "Repeat lipid profile and resting 12-lead ECG. Evaluate adherence to low-saturated fat Mediterranean dietary regimen.",
                "status": "Scheduled"
            },
            {
                "patient": patient_map["Kavita Patel"],
                "days_ahead": 120,
                "reason": "Routine Annual Preventive Cardiovascular Checkup",
                "notes": "Optimal cardiometabolic parameters. Continue regular exercise routine and healthy diet.",
                "status": "Scheduled"
            },
            {
                "patient": patient_map["Vikram Singh"],
                "days_ahead": 2,
                "reason": "Pre-Catheterization Evaluation & Cardiac Enzyme Review",
                "notes": "Urgent review prior to scheduled elective coronary angiography. Check serum creatinine and electrolyte levels.",
                "status": "Scheduled"
            },
            {
                "patient": patient_map["Leela Desai"],
                "days_ahead": 10,
                "reason": "BP Monitoring & Exercise Prescription Review",
                "notes": "Assess blood pressure response to ACE inhibitor therapy and progress with cardiac rehabilitation walking program.",
                "status": "Scheduled"
            }
        ]
        
        for fol in followup_samples:
            pid = fol["patient"]["_id"]
            existing_f = followups_col.find_one({"patient_id": pid, "reason": fol["reason"]})
            if not existing_f:
                sched_dt = datetime.datetime.utcnow() + datetime.timedelta(days=fol["days_ahead"])
                f_doc = {
                    "_id": str(uuid.uuid4()),
                    "patient_id": pid,
                    "patient_name": fol["patient"]["name"],
                    "doctor_id": fol["patient"]["doctor_id"],
                    "doctor_name": fol["patient"]["doctor_name"],
                    "scheduled_date": sched_dt,
                    "reason": fol["reason"],
                    "notes": fol["notes"],
                    "status": fol["status"],
                    "created_at": datetime.datetime.utcnow() - datetime.timedelta(days=10)
                }
                followups_col.insert_one(f_doc)
                print(f"Scheduled follow-up for {fol['patient']['name']}: {fol['reason']}")
                
    print("Database seeding completed successfully!")
    return {
        "success": True, 
        "message": "Seeded doctors, patients, assessments, reports, and follow-ups successfully!"
    }