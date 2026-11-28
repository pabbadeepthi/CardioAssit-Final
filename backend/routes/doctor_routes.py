from flask import Blueprint, request, jsonify
from database.db import get_patients_collection, get_assessments_collection, get_reports_collection, get_users_collection
from utils.auth_middleware import token_required, role_required
import datetime
import uuid

doctor_bp = Blueprint('doctor', __name__)

@doctor_bp.route('/doctors', methods=['GET'])
def get_doctors():
    """Returns a list of all registered cardiologists / doctors for patient selection."""
    users_col = get_users_collection()
    if users_col is None:
        return jsonify({"success": False, "message": "Database not connected"}), 500
        
    cursor = users_col.find({"role": "doctor"})
    doctors_list = []
    
    for d in cursor:
        doctors_list.append({
            "id": str(d['_id']),
            "name": d.get('name', 'Doctor'),
            "email": d.get('email', ''),
            "specialty": d.get('specialty', 'Cardiologist')
        })
        
    return jsonify({
        "success": True,
        "doctors": doctors_list
    })

@doctor_bp.route('/doctor/patients', methods=['GET'])
@token_required
@role_required('doctor')
def get_patients(current_user):
    """
    Returns only patients assigned to the authenticated doctor.
    Enforces strict doctor-patient data isolation.
    """
    patients_col = get_patients_collection()
    assessments_col = get_assessments_collection()
    reports_col = get_reports_collection()
    
    if patients_col is None:
        return jsonify({"success": False, "message": "Database not connected"}), 500
        
    doctor_id = str(current_user['id'])
    
    # Strictly isolate to patients assigned to this doctor using doctor_id matching only
    query = {"doctor_id": doctor_id}
    patients_cursor = patients_col.find(query)
    patients_list = []
    
    for p in patients_cursor:
        pid = str(p['_id'])
        
        # Find latest assessment for this patient if available
        latest_assessment = None
        all_assessments = []
        if assessments_col is not None:
            all_assessments = list(assessments_col.find({"patient_id": pid}).sort("date", -1))
            if all_assessments:
                latest_assessment = all_assessments[0]
                
        # Format visits list
        visits = []
        for a in all_assessments:
            visits.append({
                "id": str(a['_id']),
                "date": a['date'].isoformat() if hasattr(a.get('date'), 'isoformat') else a.get('date'),
                "risk": a.get('riskScore'),
                "level": a.get('riskLevel')
            })
            
        # Count reports
        reports_count = 0
        if reports_col is not None:
            reports_count = reports_col.count_documents({"patient_id": pid})

        # Extract vitals from latest assessment if present
        vitals = {}
        shap_factors = []
        concerns = p.get('concernList', [])
        priority = p.get('priority', 'Normal')
        last_visit = p.get('last_assessment_date')
        
        if latest_assessment:
            input_d = latest_assessment.get('input_data', {})
            vitals = {
                "bp": input_d.get('bloodPressure') or f"{latest_assessment.get('ml_features', {}).get('systolic_bp', 120)}/{latest_assessment.get('ml_features', {}).get('diastolic_bp', 80)}",
                "heartRate": input_d.get('heartRate') or input_d.get('restingHeartRate') or "—",
                "cholesterol": input_d.get('cholesterol') or "Normal",
                "bloodSugar": input_d.get('bloodSugar') or "Normal"
            }
            shap_factors = latest_assessment.get('shap_factors', [])
            concerns = latest_assessment.get('concerns', concerns)
            priority = latest_assessment.get('priority', priority)
            last_visit = latest_assessment.get('date', last_visit)
            
        patients_list.append({
            "id": pid,
            "name": p.get('name', 'Unknown'),
            "email": p.get('email', ''),
            "age": p.get('age', '—'),
            "gender": p.get('gender', '—'),
            "phone": p.get('phone', '—'),
            "riskLevel": p.get('riskLevel', latest_assessment.get('riskLevel') if latest_assessment else 'Unknown'),
            "riskScore": p.get('riskScore', latest_assessment.get('riskScore') if latest_assessment else None),
            "reviewStatus": p.get('reviewStatus', 'Pending'),
            "doctorReview": p.get('doctorReview', 'Pending'),
            "clinicalNotes": p.get('clinicalNotes', ''),
            "priority": priority,
            "concernList": concerns,
            "vitals": vitals,
            "shap": shap_factors,
            "visits": visits,
            "reportsCount": reports_count,
            "lastVisit": last_visit.isoformat() if hasattr(last_visit, 'isoformat') else last_visit,
            "doctor_id": p.get('doctor_id'),
            "doctor_name": p.get('doctor_name'),
            "doctor_specialty": p.get('doctor_specialty')
        })
        
    return jsonify({
        "success": True,
        "patients": patients_list,
        "total_patients": patients_col.count_documents({})
    })

@doctor_bp.route('/doctor/patients/<patient_id>', methods=['GET'])
@token_required
@role_required('doctor')
def get_patient_details(current_user, patient_id):
    """
    Returns clinical details for a patient.
    Enforces authorization check: patient must be assigned to this doctor.
    """
    patients_col = get_patients_collection()
    assessments_col = get_assessments_collection()
    reports_col = get_reports_collection()
    
    if patients_col is None:
        return jsonify({"success": False, "message": "Database not connected"}), 500
        
    p = patients_col.find_one({"_id": patient_id})
    if not p:
        return jsonify({"success": False, "message": "Patient not found"}), 404
        
    # Ownership authorization check
    doctor_id = str(current_user['id'])
    assigned_doc_id = str(p.get('doctor_id', ''))
    if assigned_doc_id != doctor_id:
        return jsonify({
            "success": False,
            "message": "Access denied: this patient is not assigned to your clinical care."
        }), 403
        
    # Get all assessments
    assessments = []
    if assessments_col is not None:
        assessments = list(assessments_col.find({"patient_id": patient_id}).sort("date", -1))
        
    # Get all reports
    reports = []
    if reports_col is not None:
        reps = reports_col.find({"patient_id": patient_id}).sort("uploaded_at", -1)
        for r in reps:
            reports.append({
                "id": str(r['_id']),
                "title": r.get('title', 'Medical Report'),
                "report_type": r.get('report_type', 'General'),
                "report_date": r['report_date'].isoformat() if hasattr(r.get('report_date'), 'isoformat') else r.get('report_date'),
                "notes": r.get('notes', ''),
                "extracted_values": r.get('extracted_values', {}),
                "filename": r.get('filename', ''),
                "stored_filename": r.get('stored_filename'),
                "has_file": bool(r.get('stored_filename'))
            })
            
    latest = assessments[0] if assessments else None
    
    return jsonify({
        "success": True,
        "patient": {
            "id": str(p['_id']),
            "name": p.get('name', 'Unknown'),
            "email": p.get('email', ''),
            "age": p.get('age', '—'),
            "gender": p.get('gender', '—'),
            "phone": p.get('phone', '—'),
            "riskLevel": p.get('riskLevel', latest.get('riskLevel') if latest else 'Unknown'),
            "riskScore": p.get('riskScore', latest.get('riskScore') if latest else None),
            "reviewStatus": p.get('reviewStatus', 'Pending'),
            "doctorReview": p.get('doctorReview', 'Pending'),
            "clinicalNotes": p.get('clinicalNotes', ''),
            "priority": latest.get('priority', 'Normal') if latest else 'Normal',
            "concerns": latest.get('concerns', []) if latest else [],
            "assessmentsCount": len(assessments),
            "reports": reports,
            "doctor_id": p.get('doctor_id'),
            "doctor_name": p.get('doctor_name'),
            "doctor_specialty": p.get('doctor_specialty')
        }
    })

@doctor_bp.route('/doctor/review', methods=['POST'])
@token_required
@role_required('doctor')
def save_doctor_review(current_user):
    """
    Saves clinical notes and review status for an assigned patient.
    Enforces authorization check.
    """
    data = request.json or {}
    patient_id = data.get('patientId')
    if not patient_id:
        return jsonify({"success": False, "message": "patientId is required"}), 400
        
    patients_col = get_patients_collection()
    assessments_col = get_assessments_collection()
    
    if patients_col is None:
        return jsonify({"success": False, "message": "Database not connected"}), 500
        
    p = patients_col.find_one({"_id": patient_id})
    if not p:
        return jsonify({"success": False, "message": "Patient not found"}), 404
        
    # Ownership check
    doctor_id = str(current_user['id'])
    if str(p.get('doctor_id', '')) != doctor_id:
        return jsonify({
            "success": False,
            "message": "Access denied: you can only review patients assigned to your care."
        }), 403
        
    notes = data.get('notes', '')
    status = data.get('status', 'Reviewed')
    
    # Update patient
    patients_col.update_one(
        {"_id": patient_id},
        {"$set": {
            "clinicalNotes": notes,
            "doctorReview": status,
            "reviewStatus": status,
            "reviewed_at": datetime.datetime.utcnow()
        }}
    )
    
    # Also update latest assessment if exists
    if assessments_col is not None:
        assessments_col.update_many(
            {"patient_id": patient_id},
            {"$set": {
                "clinicalNotes": notes,
                "doctorReview": status,
                "reviewStatus": status
            }}
        )
        
    return jsonify({
        "success": True,
        "message": f"Review saved successfully (Status: {status})"
    })
