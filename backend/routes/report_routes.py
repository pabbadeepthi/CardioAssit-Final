from flask import Blueprint, request, jsonify, send_from_directory
from database.db import get_reports_collection, get_patients_collection
from utils.auth_middleware import token_required
from services.storage_service import get_storage, DiskStorage
import datetime
import uuid
import os
from werkzeug.utils import secure_filename
from services.report_processor import process_report_file

report_bp = Blueprint('reports', __name__)

UPLOAD_FOLDER = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'uploads')
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

ALLOWED_EXTENSIONS = {'pdf', 'png', 'jpg', 'jpeg', 'bmp', 'tiff'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

@report_bp.route('/reports', methods=['GET'])
@token_required
def get_reports(current_user):
    """
    Gets reports with strict role-based isolation:
    - Patients can only retrieve their own reports.
    - Doctors can only retrieve reports for patients assigned to them.
    """
    reports_col = get_reports_collection()
    patients_col = get_patients_collection()
    
    if reports_col is None:
        return jsonify({"success": False, "message": "Database not connected"}), 500
        
    user_id = str(current_user['id'])
    role = str(current_user['role']).lower()
    
    requested_pid = request.args.get('patient_id')
    
    query = {}
    if role == 'patient':
        # Patients are strictly locked to their own records
        query['patient_id'] = user_id
    elif role == 'doctor':
        if requested_pid:
            # Check if this patient is currently assigned to this doctor
            if patients_col is not None:
                assigned_patient = patients_col.find_one({"_id": requested_pid, "doctor_id": user_id})
                if not assigned_patient:
                    return jsonify({
                        "success": False,
                        "message": "Access denied: patient is not assigned to your clinical care."
                    }), 403
            query['patient_id'] = requested_pid
        else:
            # Return all reports belonging strictly to patients CURRENTLY assigned to this doctor.
            # A previous doctor loses access once a patient changes doctors.
            if patients_col is not None:
                assigned_pids = [str(p['_id']) for p in patients_col.find({"doctor_id": user_id}, {"_id": 1})]
                query['patient_id'] = {'$in': assigned_pids}
            else:
                query['patient_id'] = {'$in': []}
    else:
        return jsonify({"success": False, "message": "Access forbidden."}), 403
        
    cursor = reports_col.find(query).sort("uploaded_at", -1)
    reports = []
    patient_cache = {}
    
    for r in cursor:
        pid = r.get('patient_id')
        pname = r.get('patient_name')
        doc_id = r.get('doctor_id')
        doc_name = r.get('doctor_name')
        
        if (not pname or not doc_name) and (patients_col is not None) and pid:
            if pid not in patient_cache:
                p_doc = patients_col.find_one({"_id": pid})
                patient_cache[pid] = p_doc if p_doc else {}
            cached_p = patient_cache[pid]
            if not pname:
                pname = cached_p.get('name', 'Unknown')
            if not doc_name:
                doc_name = cached_p.get('doctor_name')
            if not doc_id:
                doc_id = cached_p.get('doctor_id')
            
        stored_filename = r.get('stored_filename')
        file_url = f"/api/reports/file/{stored_filename}" if stored_filename else None

        reports.append({
            "id": str(r['_id']),
            "patient_id": pid,
            "patient_name": pname or "Patient",
            "doctor_id": doc_id,
            "doctor_name": doc_name,
            "title": r.get('title', 'Medical Report'),
            "report_type": r.get('report_type', 'General'),
            "report_date": r['report_date'].isoformat() if hasattr(r.get('report_date'), 'isoformat') else r.get('report_date'),
            "notes": r.get('notes', ''),
            "uploaded_at": r['uploaded_at'].isoformat() if hasattr(r.get('uploaded_at'), 'isoformat') else r.get('uploaded_at'),
            "extracted_values": r.get('extracted_values', {}),
            "filename": r.get('filename', ''),
            "stored_filename": stored_filename,
            "file_url": file_url,
            "has_file": bool(stored_filename)
        })
        
    return jsonify({"success": True, "reports": reports})

@report_bp.route('/reports', methods=['POST'])
@token_required
def add_report(current_user):
    """
    Accepts multipart/form-data with file or JSON metadata.
    Enforces authorization:
    - Patient can only upload for self.
    - Doctor can only upload for an assigned patient.
    """
    reports_col = get_reports_collection()
    patients_col = get_patients_collection()
    
    if reports_col is None:
        return jsonify({"success": False, "message": "Database not connected"}), 500
        
    is_form = request.form and len(request.form) > 0
    data = request.form if is_form else (request.get_json(silent=True) or {})
    
    patient_id = data.get('patient_id')
    if not patient_id:
        return jsonify({"success": False, "message": "Patient ID is required"}), 400
        
    patient_id = str(patient_id)
    user_id = str(current_user['id'])
    role = str(current_user['role']).lower()
    
    # Ownership authorization check
    if role == 'patient':
        if user_id != patient_id:
            return jsonify({
                "success": False,
                "message": "Access denied: you can only upload reports for yourself."
            }), 403
    elif role == 'doctor':
        if patients_col is not None:
            assigned = patients_col.find_one({"_id": patient_id, "doctor_id": user_id})
            if not assigned:
                return jsonify({
                    "success": False,
                    "message": "Access denied: patient is not assigned to your clinical care."
                }), 403
    else:
        return jsonify({"success": False, "message": "Access forbidden."}), 403
        
    title = data.get('title', 'Medical Report')
    report_type = data.get('report_type', 'General')
    report_date_str = data.get('report_date')
    notes = data.get('notes', '')
    
    # Find patient name and assigned doctor for ease of routing
    patient_name = "Patient"
    doctor_id = None
    doctor_name = None
    if patients_col is not None:
        p_doc = patients_col.find_one({"_id": patient_id})
        if p_doc:
            patient_name = p_doc.get('name', 'Patient')
            doctor_id = p_doc.get('doctor_id')
            doctor_name = p_doc.get('doctor_name')
        
    try:
        if report_date_str:
            report_date = datetime.datetime.fromisoformat(report_date_str.replace('Z', '+00:00'))
        else:
            report_date = datetime.datetime.utcnow()
    except Exception:
        try:
            report_date = datetime.datetime.strptime(str(report_date_str)[:10], '%Y-%m-%d')
        except Exception:
            report_date = datetime.datetime.utcnow()
        
    extracted_values = {}
    stored_filename = None
    orig_filename = None
    
    # Process uploaded file if present
    if 'file' in request.files:
        file = request.files['file']
        if file and file.filename != '':
            if not allowed_file(file.filename):
                return jsonify({
                    "success": False,
                    "message": "Invalid file format. Allowed formats: PDF, PNG, JPG, JPEG, BMP, TIFF."
                }), 400
                
            orig_filename = secure_filename(file.filename)
            stored_filename = f"{uuid.uuid4().hex[:12]}_{orig_filename}"
            temp_path = os.path.join(UPLOAD_FOLDER, stored_filename)
            file.save(temp_path)
            
            # Extract values via PyMuPDF / EasyOCR
            try:
                extracted_values = process_report_file(temp_path, orig_filename)
            except Exception as e:
                print(f"Warning: OCR processing error: {e}")
                extracted_values = {}

            # Store persistently using storage abstraction (R2 / Disk)
            try:
                storage = get_storage()
                storage.save_file(temp_path, stored_filename, content_type=file.content_type)
                # If remote storage is used, clean up temporary local file
                if not isinstance(storage, DiskStorage):
                    try:
                        os.remove(temp_path)
                    except Exception:
                        pass
            except Exception as e:
                print(f"Warning: Persistent storage upload error: {e}")
            
    r_id = str(uuid.uuid4())
    doc = {
        "_id": r_id,
        "patient_id": patient_id,
        "patient_name": patient_name,
        "doctor_id": doctor_id,
        "doctor_name": doctor_name,
        "title": title or "Medical Report",
        "report_type": report_type or "General",
        "report_date": report_date,
        "notes": notes,
        "filename": orig_filename,
        "stored_filename": stored_filename,
        "uploaded_at": datetime.datetime.utcnow(),
        "extracted_values": extracted_values
    }
    
    reports_col.insert_one(doc)
    
    msg = "Report uploaded and clinical values extracted!" if extracted_values else "Report saved successfully!"
    
    return jsonify({
        "success": True, 
        "message": msg,
        "report_id": r_id,
        "extracted_values": extracted_values,
        "file_url": f"/api/reports/file/{stored_filename}" if stored_filename else None
    })

@report_bp.route('/reports/file/<filename>', methods=['GET'])
@token_required
def get_report_file(current_user, filename):
    """
    Serves the uploaded medical report file for viewing or download.
    Enforces token validation and ownership verification:
    - Patient can only download their own reports.
    - Doctor can only download reports for patients assigned to them.
    """
    clean_filename = secure_filename(filename)
    if not clean_filename:
        return jsonify({"success": False, "message": "Invalid filename"}), 400
        
    reports_col = get_reports_collection()
    patients_col = get_patients_collection()
    
    if reports_col is None:
        return jsonify({"success": False, "message": "Database not connected"}), 500
        
    report = reports_col.find_one({"stored_filename": clean_filename})
    if not report:
        return jsonify({"success": False, "message": "Report file not found"}), 404
        
    user_id = str(current_user['id'])
    role = str(current_user['role']).lower()
    report_pid = str(report.get('patient_id', ''))
    
    # Ownership verification
    if role == 'patient':
        if user_id != report_pid:
            return jsonify({
                "success": False,
                "message": "Access denied: you cannot access other patients' report files."
            }), 403
    elif role == 'doctor':
        # Enforce current doctor-patient assignment check: previous doctor loses access
        if patients_col is None:
            return jsonify({"success": False, "message": "Database not connected"}), 500
            
        patient = patients_col.find_one({"_id": report_pid, "doctor_id": user_id})
        if not patient:
            return jsonify({
                "success": False,
                "message": "Access denied: patient is not currently assigned to your clinical care."
            }), 403
    else:
        return jsonify({"success": False, "message": "Access forbidden."}), 403

    storage = get_storage()
    response = storage.serve_file(clean_filename, download_name=report.get('filename') or clean_filename)
    if response is None:
        return jsonify({"success": False, "message": "Report file not found"}), 404
    return response

@report_bp.route('/reports/<report_id>', methods=['DELETE'])
@token_required
def delete_report(current_user, report_id):
    """Allows authorized patient or assigned doctor to remove a report."""
    reports_col = get_reports_collection()
    patients_col = get_patients_collection()
    
    if reports_col is None:
        return jsonify({"success": False, "message": "Database not connected"}), 500
        
    rep = reports_col.find_one({"_id": report_id})
    if not rep:
        return jsonify({"success": False, "message": "Report not found"}), 404
        
    user_id = str(current_user['id'])
    role = str(current_user['role']).lower()
    report_pid = str(rep.get('patient_id', ''))
    
    # Authorization verification
    if role == 'patient':
        if user_id != report_pid:
            return jsonify({
                "success": False,
                "message": "Access denied: you can only delete your own reports."
            }), 403
    elif role == 'doctor':
        # Enforce current doctor-patient assignment check: previous doctor cannot delete
        if patients_col is None:
            return jsonify({"success": False, "message": "Database not connected"}), 500
            
        patient = patients_col.find_one({"_id": report_pid, "doctor_id": user_id})
        if not patient:
            return jsonify({
                "success": False,
                "message": "Access denied: patient is not currently assigned to your clinical care."
            }), 403
    else:
        return jsonify({"success": False, "message": "Access forbidden."}), 403
        
    # Delete file from storage (R2 or local disk)
    if rep.get('stored_filename'):
        try:
            storage = get_storage()
            storage.delete_file(rep['stored_filename'])
        except Exception as e:
            print(f"Could not delete physical file: {e}")
            
    reports_col.delete_one({"_id": report_id})
    return jsonify({"success": True, "message": "Report deleted successfully"})
