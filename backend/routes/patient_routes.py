from flask import Blueprint, jsonify, request
from database.db import get_assessments_collection, get_patients_collection, get_reports_collection, get_followups_collection, get_users_collection
from utils.auth_middleware import token_required, role_required
import datetime

patient_bp = Blueprint('patient', __name__)

@patient_bp.route('/patients/<patient_id>/overview', methods=['GET'])
@token_required
def get_patient_overview(current_user, patient_id):
    """
    Returns aggregated data for the patient dashboard.
    Authorization: Patient can view own records; assigned doctor can view their patient's records.
    """
    patients_col = get_patients_collection()
    assessments_col = get_assessments_collection()
    reports_col = get_reports_collection()
    followups_col = get_followups_collection()
    users_col = get_users_collection()
    
    if patients_col is None:
        return jsonify({"success": False, "message": "Database not connected"}), 500
        
    user_id = str(current_user['id'])
    role = str(current_user['role']).lower()
    
    # Check patient self-access before querying database
    if role == 'patient' and user_id != str(patient_id):
        return jsonify({
            "success": False,
            "message": "Access denied: patients can only access their own records."
        }), 403
        
    patient = patients_col.find_one({"_id": patient_id})
    if not patient:
        return jsonify({"success": False, "message": "Patient not found"}), 404
        
    if role == 'doctor':
        assigned_doc_id = str(patient.get('doctor_id', ''))
        if assigned_doc_id != user_id:
            return jsonify({
                "success": False,
                "message": "Access denied: this patient is not assigned to your clinical care."
            }), 403
    elif role != 'patient':
        return jsonify({"success": False, "message": "Access forbidden."}), 403
        
    # Get latest assessment
    latest_assessment = None
    if assessments_col is not None:
        latest = assessments_col.find_one({"patient_id": patient_id}, sort=[("date", -1)])
        if latest:
            latest_assessment = {
                "id": str(latest['_id']),
                "date": latest['date'].isoformat() if hasattr(latest['date'], 'isoformat') else latest['date'],
                "riskScore": latest.get('riskScore'),
                "riskLevel": latest.get('riskLevel'),
                "probability": latest.get('probability'),
                "shap_factors": latest.get('shap_factors', []),
                "concerns": latest.get('concerns', []),
                "priority": latest.get('priority', 'Normal')
            }
            
    # Get recent reports
    reports = []
    if reports_col is not None:
        reps = reports_col.find({"patient_id": patient_id}).sort("uploaded_at", -1).limit(5)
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
            
    # Get scheduled followups
    followups = []
    if followups_col is not None:
        fol_cursor = followups_col.find({"patient_id": patient_id, "status": "Scheduled"}).sort("scheduled_date", 1).limit(5)
        for f in fol_cursor:
            followups.append({
                "id": str(f['_id']),
                "scheduled_date": f['scheduled_date'].isoformat() if hasattr(f['scheduled_date'], 'isoformat') else f['scheduled_date'],
                "reason": f.get('reason', ''),
                "notes": f.get('notes', ''),
                "status": f.get('status', 'Scheduled'),
                "doctor_name": f.get('doctor_name', 'Consulting Cardiologist')
            })
            
    # Look up doctor details if assigned
    doc_info = None
    if patient.get('doctor_id') and users_col is not None:
        doc = users_col.find_one({"_id": patient.get('doctor_id'), "role": "doctor"})
        if not doc:
            try:
                from bson import ObjectId
                doc = users_col.find_one({"_id": ObjectId(patient.get('doctor_id')), "role": "doctor"})
            except Exception:
                doc = None
        if doc:
            doc_info = {
                "id": str(doc['_id']),
                "name": doc.get('name', 'Doctor'),
                "email": doc.get('email', ''),
                "specialty": doc.get('specialty', 'Cardiologist')
            }

    return jsonify({
        "success": True,
        "patient": {
            "id": str(patient['_id']),
            "name": patient.get('name', 'Patient'),
            "email": patient.get('email', ''),
            "age": patient.get('age'),
            "gender": patient.get('gender'),
            "phone": patient.get('phone'),
            "riskLevel": patient.get('riskLevel'),
            "riskScore": patient.get('riskScore'),
            "clinicalNotes": patient.get('clinicalNotes', ''),
            "doctorReview": patient.get('doctorReview', 'Pending'),
            "doctor_id": patient.get('doctor_id'),
            "doctor_name": patient.get('doctor_name'),
            "doctor_specialty": patient.get('doctor_specialty'),
            "doctor_email": patient.get('doctor_email')
        },
        "assigned_doctor": doc_info,
        "latest_assessment": latest_assessment,
        "reports": reports,
        "followups": followups
    })

@patient_bp.route('/patients/<patient_id>/doctor', methods=['POST', 'PUT'])
@token_required
@role_required('patient')
def assign_doctor(current_user, patient_id):
    """Allows a patient to choose or change their consulting cardiologist."""
    # Authorization: Patient can only update their own assignment
    if str(current_user['id']) != str(patient_id):
        return jsonify({
            "success": False,
            "message": "Access denied: you can only update your own profile."
        }), 403
        
    data = request.json or {}
    doctor_id = data.get('doctor_id')
    
    patients_col = get_patients_collection()
    users_col = get_users_collection()
    
    if patients_col is None or users_col is None:
        return jsonify({"success": False, "message": "Database not connected"}), 500
        
    if not doctor_id:
        return jsonify({"success": False, "message": "Doctor ID is required"}), 400
        
    # Find doctor
    doctor = users_col.find_one({"_id": doctor_id, "role": "doctor"})
    if not doctor:
        try:
            from bson import ObjectId
            doctor = users_col.find_one({"_id": ObjectId(doctor_id), "role": "doctor"})
        except Exception:
            doctor = None
            
    if not doctor:
        return jsonify({"success": False, "message": "Doctor not found"}), 404
        
    doc_name = doctor.get('name', 'Doctor')
    doc_specialty = doctor.get('specialty', 'Cardiologist')
    doc_email = doctor.get('email', '')
    
    patients_col.update_one(
        {"_id": patient_id},
        {"$set": {
            "doctor_id": str(doctor['_id']),
            "doctor_name": doc_name,
            "doctor_specialty": doc_specialty,
            "doctor_email": doc_email,
            "doctor_assigned_at": datetime.datetime.utcnow()
        }}
    )
    
    return jsonify({
        "success": True,
        "message": f"Successfully selected {doc_name} as your consulting cardiologist.",
        "doctor": {
            "id": str(doctor['_id']),
            "name": doc_name,
            "specialty": doc_specialty,
            "email": doc_email
        }
    })

@patient_bp.route('/patients/<patient_id>/history', methods=['GET'])
@token_required
def get_history(current_user, patient_id):
    """
    Returns history of past assessments.
    Authorization: Patient self-access OR assigned doctor access.
    """
    patients_col = get_patients_collection()
    assessments_col = get_assessments_collection()
    
    if patients_col is None or assessments_col is None:
        return jsonify({"success": False, "message": "Database not connected"}), 500
        
    user_id = str(current_user['id'])
    role = str(current_user['role']).lower()
    
    # Check patient self-access before querying database
    if role == 'patient' and user_id != str(patient_id):
        return jsonify({
            "success": False,
            "message": "Access denied: cannot access another patient's history."
        }), 403
        
    patient = patients_col.find_one({"_id": patient_id})
    if not patient:
        return jsonify({"success": False, "message": "Patient not found"}), 404
        
    if role == 'doctor':
        if str(patient.get('doctor_id', '')) != user_id:
            return jsonify({
                "success": False,
                "message": "Access denied: patient is not assigned to your care."
            }), 403
    elif role != 'patient':
        return jsonify({"success": False, "message": "Access forbidden."}), 403
        
    cursor = assessments_col.find({"patient_id": patient_id}).sort("date", -1)
    history = []
    
    for a in cursor:
        history.append({
            "id": str(a['_id']),
            "date": a['date'].isoformat() if hasattr(a['date'], 'isoformat') else a['date'],
            "riskScore": a.get('riskScore'),
            "riskLevel": a.get('riskLevel'),
            "concerns": a.get('concerns', []),
            "priority": a.get('priority', 'Normal Priority'),
            "reviewStatus": a.get('reviewStatus', 'Pending')
        })
        
    return jsonify({
        "success": True,
        "history": history
    })
