from flask import Blueprint, request, jsonify
from ml.predict import predict_risk
from ml.explain import generate_explanation
from services.concern_service import detect_concerns
from services.priority_service import calculate_priority
from database.db import get_assessments_collection, get_patients_collection
from utils.auth_middleware import token_required
import datetime
import uuid

assessment_bp = Blueprint('assessment', __name__)

@assessment_bp.route('/assess', methods=['POST'])
@token_required
def assess(current_user):
    data = request.json or {}
    if not data or 'patient_id' not in data:
        return jsonify({"success": False, "message": "Patient ID is required"}), 400
        
    patient_id = str(data['patient_id'])
    user_id = str(current_user['id'])
    role = str(current_user['role']).lower()
    
    patients = get_patients_collection()
    if patients is None:
        return jsonify({"success": False, "message": "Database not connected"}), 500
        
    patient = patients.find_one({"_id": patient_id})
    if not patient:
        return jsonify({"success": False, "message": "Patient not found"}), 404
        
    # Authorization check:
    # A patient may only submit an assessment for themselves.
    # A doctor may submit an assessment for a patient assigned to them.
    if role == 'patient':
        if user_id != patient_id:
            return jsonify({
                "success": False,
                "message": "Access denied: patients can only perform assessments for themselves."
            }), 403
    elif role == 'doctor':
        assigned_doc_id = str(patient.get('doctor_id', ''))
        if assigned_doc_id != user_id:
            return jsonify({
                "success": False,
                "message": "Access denied: patient is not assigned to your clinical care."
            }), 403
    else:
        return jsonify({"success": False, "message": "Access forbidden."}), 403
    
    # 1. Map input to ML features
    # Expected by model: age, gender, height, weight, systolic_bp, diastolic_bp, cholesterol, glucose, smoke, alco, active
    try:
        if '/' in str(data.get('bloodPressure', '')):
            sys, dia = map(float, data['bloodPressure'].split('/'))
        else:
            sys, dia = 120.0, 80.0
            
        ml_input = {
            'age': float(data.get('age', 0)),
            'gender': 1.0 if str(data.get('gender', '')).lower() == 'male' else 0.0,
            'height': float(data.get('height', 0)),
            'weight': float(data.get('weight', 0)),
            'systolic_bp': sys,
            'diastolic_bp': dia,
            'cholesterol': 1.0 if 'normal' in str(data.get('cholesterol')).lower() else (3.0 if 'high' in str(data.get('cholesterol')).lower() else 2.0),
            'glucose': 1.0 if 'normal' in str(data.get('bloodSugar')).lower() else (3.0 if 'high' in str(data.get('bloodSugar')).lower() else 2.0),
            'smoke': 1.0 if 'yes' in str(data.get('smoking')).lower() else 0.0,
            'alco': 1.0 if 'yes' in str(data.get('alcohol')).lower() else 0.0,
            'active': 1.0 if 'moderate' in str(data.get('physicalActivity')).lower() or 'high' in str(data.get('physicalActivity')).lower() else 0.0
        }
    except Exception as e:
        return jsonify({"success": False, "message": f"Invalid input format: {str(e)}"}), 400

    # 2. ML Prediction (XGBoost)
    prediction_res = predict_risk(ml_input)
    if not prediction_res['success']:
        return jsonify({"success": False, "message": "Prediction failed", "error": prediction_res.get('error')}), 500
        
    # 3. SHAP Explanation
    shap_res = generate_explanation(prediction_res['scaled_input'])
    
    # 4. Concern Detection
    concerns = detect_concerns(ml_input, data.get('symptoms', {}))
    
    # 5. Case Priority
    priority = calculate_priority(prediction_res['riskLevel'], concerns)
    
    # 6. Save Assessment to MongoDB
    assessment_id = str(uuid.uuid4())
    assessment_doc = {
        "_id": assessment_id,
        "patient_id": patient_id,
        "date": datetime.datetime.utcnow(),
        "input_data": data,
        "ml_features": ml_input,
        "riskScore": prediction_res['riskScore'],
        "riskLevel": prediction_res['riskLevel'],
        "probability": prediction_res['probability'],
        "shap_factors": shap_res.get('factors', []),
        "concerns": concerns,
        "priority": priority,
        "reviewStatus": "Pending",
        "doctorReview": "Pending"
    }
    
    assessments = get_assessments_collection()
    if assessments is not None:
        assessments.insert_one(assessment_doc)
        
    # Update patient's latest risk level in patients collection for quick dashboard access
    if patients is not None:
        patients.update_one(
            {"_id": patient_id},
            {"$set": {
                "riskLevel": prediction_res['riskLevel'],
                "riskScore": prediction_res['riskScore'],
                "reviewStatus": "Pending",
                "doctorReview": "Pending",
                "last_assessment_date": datetime.datetime.utcnow()
            }}
        )
        
    return jsonify({
        "success": True,
        "assessment_id": assessment_id,
        "riskScore": prediction_res['riskScore'],
        "riskLevel": prediction_res['riskLevel'],
        "factors": shap_res.get('factors', []),
        "concerns": concerns,
        "priority": priority
    })
