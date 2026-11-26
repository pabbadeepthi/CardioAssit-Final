from flask import Blueprint, request, jsonify
from database.db import get_followups_collection, get_patients_collection, get_users_collection
from utils.auth_middleware import token_required
import datetime
import uuid

followup_bp = Blueprint('followups', __name__)

@followup_bp.route('/followups', methods=['GET'])
@token_required
def get_all_followups(current_user):
    """
    Gets followups with strict role-based data isolation:
    - Patients only see their own appointments.
    - Doctors only see appointments for their assigned patients.
    """
    followups_col = get_followups_collection()
    patients_col = get_patients_collection()
    
    if followups_col is None or patients_col is None:
        return jsonify({"success": False, "message": "Database not connected"}), 500
        
    user_id = str(current_user['id'])
    role = str(current_user['role']).lower()
    
    query = {}
    if role == 'patient':
        query['patient_id'] = user_id
    elif role == 'doctor':
        assigned_pids = []
        if patients_col is not None:
            assigned_pids = [str(p['_id']) for p in patients_col.find({"doctor_id": user_id}, {"_id": 1})]
            
        requested_pid = request.args.get('patient_id')
        if requested_pid:
            # Verify patient is currently assigned to this doctor
            if requested_pid not in assigned_pids:
                return jsonify({
                    "success": False,
                    "message": "Access denied: patient is not assigned to your clinical care."
                }), 403
            query['patient_id'] = requested_pid
        else:
            # Strictly return follow-ups for patients CURRENTLY assigned to this doctor.
            # A previous doctor loses access once a patient changes doctors.
            query['patient_id'] = {'$in': assigned_pids}
    else:
        return jsonify({"success": False, "message": "Access forbidden."}), 403
        
    cursor = followups_col.find(query).sort("scheduled_date", 1)
    followups = []
    
    for f in cursor:
        p = patients_col.find_one({"_id": f['patient_id']})
        patient_name = p.get('name', 'Unknown') if p else 'Unknown'
        
        followups.append({
            "id": str(f['_id']),
            "patient_id": f['patient_id'],
            "patient_name": patient_name,
            "doctor_id": f.get('doctor_id'),
            "doctor_name": f.get('doctor_name'),
            "scheduled_date": f['scheduled_date'].isoformat() if hasattr(f['scheduled_date'], 'isoformat') else f['scheduled_date'],
            "reason": f.get('reason', 'Routine check'),
            "notes": f.get('notes', ''),
            "status": f.get('status', 'Scheduled'),
            "created_at": f['created_at'].isoformat() if hasattr(f.get('created_at'), 'isoformat') else f.get('created_at')
        })
        
    return jsonify({"success": True, "followups": followups})

@followup_bp.route('/followups', methods=['POST'])
@token_required
def create_followup(current_user):
    """
    Creates a new follow-up appointment.
    - Patient can create a follow-up request for themselves.
    - Doctor can create a follow-up for an assigned patient.
    """
    data = request.json or {}
    followups_col = get_followups_collection()
    patients_col = get_patients_collection()
    users_col = get_users_collection()
    
    if followups_col is None or patients_col is None:
        return jsonify({"success": False, "message": "Database not connected"}), 500
        
    if not data or 'patient_id' not in data or 'scheduled_date' not in data:
        return jsonify({"success": False, "message": "Patient ID and Date required"}), 400
        
    user_id = str(current_user['id'])
    role = str(current_user['role']).lower()
    patient_id = str(data['patient_id'])
    
    # Ownership and assignment validation
    if role == 'patient':
        if user_id != patient_id:
            return jsonify({
                "success": False,
                "message": "Access denied: you can only schedule follow-ups for yourself."
            }), 403
    elif role == 'doctor':
        assigned = patients_col.find_one({"_id": patient_id, "doctor_id": user_id})
        if not assigned:
            return jsonify({
                "success": False,
                "message": "Access denied: patient is not assigned to your clinical care."
            }), 403
    else:
        return jsonify({"success": False, "message": "Access forbidden."}), 403
        
    try:
        sched_date = datetime.datetime.fromisoformat(data['scheduled_date'].replace('Z', '+00:00'))
    except Exception:
        try:
            sched_date = datetime.datetime.strptime(data['scheduled_date'][:10], '%Y-%m-%d')
        except Exception:
            sched_date = datetime.datetime.utcnow() + datetime.timedelta(days=7)
        
    doctor_id = data.get('doctor_id')
    doctor_name = data.get('doctor_name')
    
    # If caller is doctor, use their credentials
    if role == 'doctor':
        doctor_id = user_id
        if users_col is not None and not doctor_name:
            doc_user = users_col.find_one({"_id": user_id})
            if doc_user:
                doctor_name = doc_user.get('name')
    else:
        # If caller is patient, use assigned doctor
        p = patients_col.find_one({"_id": patient_id})
        if p:
            doctor_id = doctor_id or p.get('doctor_id')
            doctor_name = doctor_name or p.get('doctor_name')
            
    f_id = str(uuid.uuid4())
    doc = {
        "_id": f_id,
        "patient_id": patient_id,
        "doctor_id": doctor_id,
        "doctor_name": doctor_name,
        "scheduled_date": sched_date,
        "reason": data.get('reason', 'Cardiovascular checkup'),
        "notes": data.get('notes', ''),
        "status": data.get('status', 'Scheduled'),
        "created_at": datetime.datetime.utcnow()
    }
    
    followups_col.insert_one(doc)
    
    return jsonify({
        "success": True, 
        "message": "Follow-up appointment scheduled successfully",
        "followup": {
            "id": f_id,
            "status": doc['status'],
            "scheduled_date": sched_date.isoformat()
        }
    })

@followup_bp.route('/followups/<followup_id>', methods=['PATCH'])
@token_required
def update_followup(current_user, followup_id):
    """
    Updates follow-up appointment status.
    Verifies that caller is either the assigned doctor or the patient.
    """
    data = request.json or {}
    followups_col = get_followups_collection()
    
    if followups_col is None:
        return jsonify({"success": False, "message": "Database not connected"}), 500
        
    if not data or 'status' not in data:
        return jsonify({"success": False, "message": "Status required"}), 400
        
    f = followups_col.find_one({"_id": followup_id})
    if not f:
        return jsonify({"success": False, "message": "Follow-up not found"}), 404
        
    user_id = str(current_user['id'])
    role = str(current_user['role']).lower()
    
    # Ownership and current doctor assignment check
    if role == 'patient' and str(f.get('patient_id', '')) != user_id:
        return jsonify({"success": False, "message": "Access denied"}), 403
    elif role == 'doctor':
        # Enforce current doctor-patient assignment check: previous doctor loses access
        patient = patients_col.find_one({"_id": str(f.get('patient_id', '')), "doctor_id": user_id}) if patients_col is not None else None
        if not patient:
            return jsonify({"success": False, "message": "Access denied: patient is not currently assigned to your care."}), 403
        
    result = followups_col.update_one(
        {"_id": followup_id},
        {"$set": {"status": data['status']}}
    )
    
    return jsonify({"success": True, "message": "Status updated successfully"})

@followup_bp.route('/followups/<followup_id>', methods=['DELETE'])
@token_required
def delete_followup(current_user, followup_id):
    """
    Cancels a follow-up appointment.
    Verifies ownership before removing.
    """
    followups_col = get_followups_collection()
    if followups_col is None:
        return jsonify({"success": False, "message": "Database not connected"}), 500
        
    f = followups_col.find_one({"_id": followup_id})
    if not f:
        return jsonify({"success": False, "message": "Follow-up not found"}), 404
        
    user_id = str(current_user['id'])
    role = str(current_user['role']).lower()
    
    # Ownership and current doctor assignment check
    if role == 'patient' and str(f.get('patient_id', '')) != user_id:
        return jsonify({"success": False, "message": "Access denied"}), 403
    elif role == 'doctor':
        # Enforce current doctor-patient assignment check: previous doctor loses access
        patient = patients_col.find_one({"_id": str(f.get('patient_id', '')), "doctor_id": user_id}) if patients_col is not None else None
        if not patient:
            return jsonify({"success": False, "message": "Access denied: patient is not currently assigned to your care."}), 403
        
    followups_col.delete_one({"_id": followup_id})
    return jsonify({"success": True, "message": "Follow-up removed successfully"})
