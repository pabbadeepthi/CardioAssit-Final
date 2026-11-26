from flask import Blueprint, request, jsonify
from werkzeug.security import generate_password_hash, check_password_hash
from database.db import get_users_collection, get_patients_collection
from utils.auth_middleware import generate_jwt, token_required, extract_token, decode_jwt, revoke_token
import datetime
import uuid
import re

auth_bp = Blueprint('auth', __name__)

EMAIL_REGEX = re.compile(r'^[^@]+@[^@]+\.[^@]+$')

@auth_bp.route('/register', methods=['POST'])
def register():
    data = request.json or {}
    users = get_users_collection()
    patients = get_patients_collection()
    
    if users is None:
        return jsonify({"success": False, "message": "Database not connected"}), 500
        
    email = str(data.get('email', '')).strip().lower()
    password = str(data.get('password', ''))
    name = str(data.get('name', '')).strip()
    
    if not email or not password or not name:
        return jsonify({"success": False, "message": "Name, email, and password are required"}), 400
        
    if not EMAIL_REGEX.match(email):
        return jsonify({"success": False, "message": "Please enter a valid email address"}), 400
        
    if len(password) < 6:
        return jsonify({"success": False, "message": "Password must be at least 6 characters"}), 400
        
    # Security Rule: Public registration is strictly restricted to Patients.
    # Doctor accounts must be provisioned through administrator management.
    requested_role = str(data.get('role', 'patient')).strip().lower()
    if requested_role == 'doctor':
        return jsonify({
            "success": False, 
            "message": "Doctor account registration is restricted. Please contact clinic administration."
        }), 403
        
    role = 'patient'
    
    if users.find_one({"email": email}):
        return jsonify({"success": False, "message": "Email is already registered"}), 400
        
    user_id = str(uuid.uuid4())
    hashed_password = generate_password_hash(password)
    
    user_doc = {
        "_id": user_id,
        "email": email,
        "password": hashed_password,
        "role": role,
        "name": name,
        "specialty": None,
        "created_at": datetime.datetime.utcnow()
    }
    users.insert_one(user_doc)
    
    # Process patient demographic and doctor assignment
    doctor_id = data.get('doctor_id')
    doctor_name = None
    doctor_specialty = None
    doctor_email = None
    doc = None
    
    if doctor_id:
        doc = users.find_one({"_id": doctor_id, "role": "doctor"})
        if not doc:
            try:
                from bson import ObjectId
                doc = users.find_one({"_id": ObjectId(doctor_id), "role": "doctor"})
            except Exception:
                doc = None
        if doc:
            doctor_name = doc.get('name', 'Doctor')
            doctor_specialty = doc.get('specialty', 'Cardiologist')
            doctor_email = doc.get('email', '')

    patient_doc = {
        "_id": user_id,
        "name": name,
        "email": email,
        "age": data.get('age'),
        "gender": data.get('gender'),
        "phone": data.get('phone'),
        "doctor_id": str(doc['_id']) if (doctor_id and doc) else None,
        "doctor_name": doctor_name,
        "doctor_specialty": doctor_specialty,
        "doctor_email": doctor_email
    }
    if patients is not None:
        patients.insert_one(patient_doc)
        
    token = generate_jwt(user_id, role, email)
    
    return jsonify({
        "success": True,
        "token": token,
        "role": role,
        "patient": {
            "id": user_id,
            "name": name,
            "email": email,
            "age": data.get('age'),
            "gender": data.get('gender'),
            "phone": data.get('phone'),
            "doctor_id": patient_doc['doctor_id'],
            "doctor_name": doctor_name,
            "doctor_specialty": doctor_specialty
        }
    }), 201

@auth_bp.route('/login', methods=['POST'])
def login():
    data = request.json or {}
    users = get_users_collection()
    patients = get_patients_collection()
    
    if users is None:
        return jsonify({"success": False, "message": "Database not connected"}), 500
        
    email = str(data.get('email', '')).strip().lower()
    password = str(data.get('password', ''))
    
    if not email or not password:
        return jsonify({"success": False, "message": "Email and password are required"}), 400
        
    user = users.find_one({"email": email})
    if not user or not check_password_hash(user['password'], password):
        return jsonify({"success": False, "message": "Invalid email or password"}), 401
        
    user_id = str(user['_id'])
    role = user.get('role', 'patient').lower()
    token = generate_jwt(user_id, role, email)
    
    if role == 'patient':
        patient = {}
        if patients is not None:
            patient = patients.find_one({"_id": user['_id']}) or {}
            
        return jsonify({
            "success": True,
            "token": token,
            "role": "patient",
            "patient": {
                "id": user_id,
                "name": patient.get('name', '') or user.get('name', ''),
                "email": user['email'],
                "age": patient.get('age'),
                "gender": patient.get('gender'),
                "phone": patient.get('phone'),
                "riskLevel": patient.get('riskLevel'),
                "riskScore": patient.get('riskScore'),
                "clinicalNotes": patient.get('clinicalNotes', ''),
                "doctor_id": patient.get('doctor_id'),
                "doctor_name": patient.get('doctor_name'),
                "doctor_specialty": patient.get('doctor_specialty'),
                "doctor_email": patient.get('doctor_email')
            }
        })
    else:
        return jsonify({
            "success": True,
            "token": token,
            "role": "doctor",
            "doctor": {
                "id": user_id,
                "name": user.get('name', 'Doctor'),
                "email": user['email'],
                "specialty": user.get('specialty', 'Cardiologist')
            }
        })

@auth_bp.route('/me', methods=['GET'])
@token_required
def get_current_user_profile(current_user):
    """Returns the authenticated profile validated by JWT."""
    users = get_users_collection()
    patients = get_patients_collection()
    
    if users is None:
        return jsonify({"success": False, "message": "Database not connected"}), 500
        
    user = users.find_one({"_id": current_user['id']})
    if not user:
        try:
            from bson import ObjectId
            user = users.find_one({"_id": ObjectId(current_user['id'])})
        except Exception:
            user = None
            
    if not user:
        return jsonify({"success": False, "message": "User not found"}), 404
        
    resp = {
        "id": str(user['_id']),
        "name": user.get('name', ''),
        "email": user.get('email', ''),
        "role": user.get('role', 'patient')
    }
    
    if user.get('role') == 'patient' and patients is not None:
        p = patients.find_one({"_id": user['_id']}) or {}
        resp["doctor_id"] = p.get('doctor_id')
        resp["doctor_name"] = p.get('doctor_name')
    elif user.get('role') == 'doctor':
        resp["specialty"] = user.get('specialty', 'Cardiologist')
        
    return jsonify({"success": True, "user": resp})

@auth_bp.route('/logout', methods=['POST'])
@token_required
def logout(current_user):
    token = extract_token()
    if token:
        payload, _ = decode_jwt(token, check_revocation=False)
        if payload:
            revoke_token(jti=payload.get('jti'), exp=payload.get('exp'), token_str=token)
    return jsonify({"success": True, "message": "Signed out successfully and token revoked."})
