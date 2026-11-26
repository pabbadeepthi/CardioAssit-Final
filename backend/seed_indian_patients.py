import os
import uuid
import datetime
from pymongo import MongoClient
from dotenv import load_dotenv

# Import ML pipeline directly
from ml.predict import predict_risk
from ml.explain import generate_explanation
from services.concern_service import detect_concerns
from services.priority_service import calculate_priority

load_dotenv()

MONGO_URI = os.getenv('DATABASE_URL', 'mongodb://localhost:27017/cardioassist_app')

# Indian names for realistic synthetic demographic
PATIENTS = [
    {
        "name": "Ramesh Kumar",
        "email": "ramesh@example.com",
        "password": "password123", # Hashed normally, but we bypass auth for seeding the collection directly or we can just provide the raw for login if we insert through auth? Actually we will insert them into users/patients directly.
        "age": 55,
        "gender": "Male",
        "height": 170,
        "weight": 85, # BMI ~29
        "bloodPressure": "150/95",
        "cholesterol": "High (Above 240 mg/dL)",
        "bloodSugar": "Normal",
        "smoking": "Yes",
        "alcohol": "Yes",
        "physicalActivity": "Low",
        "symptoms": {"chestPain": True, "shortnessOfBreath": True, "dizziness": False}
    },
    {
        "name": "Priya Sharma",
        "email": "priya@example.com",
        "password": "password123",
        "age": 42,
        "gender": "Female",
        "height": 160,
        "weight": 60,
        "bloodPressure": "120/80",
        "cholesterol": "Normal (Below 200 mg/dL)",
        "bloodSugar": "Normal",
        "smoking": "No",
        "alcohol": "No",
        "physicalActivity": "High",
        "symptoms": {"chestPain": False, "shortnessOfBreath": False, "dizziness": False}
    },
    {
        "name": "Anil Desai",
        "email": "anil@example.com",
        "password": "password123",
        "age": 62,
        "gender": "Male",
        "height": 175,
        "weight": 90,
        "bloodPressure": "160/100",
        "cholesterol": "High (Above 240 mg/dL)",
        "bloodSugar": "High",
        "smoking": "Yes",
        "alcohol": "No",
        "physicalActivity": "Low",
        "symptoms": {"chestPain": True, "shortnessOfBreath": False, "dizziness": True}
    },
    {
        "name": "Kavita Patel",
        "email": "kavita@example.com",
        "password": "password123",
        "age": 50,
        "gender": "Female",
        "height": 155,
        "weight": 70,
        "bloodPressure": "135/85",
        "cholesterol": "Borderline",
        "bloodSugar": "Normal",
        "smoking": "No",
        "alcohol": "No",
        "physicalActivity": "Moderate",
        "symptoms": {"chestPain": False, "shortnessOfBreath": True, "dizziness": False}
    },
    {
        "name": "Vikram Singh",
        "email": "vikram@example.com",
        "password": "password123",
        "age": 48,
        "gender": "Male",
        "height": 180,
        "weight": 95,
        "bloodPressure": "140/90",
        "cholesterol": "Normal",
        "bloodSugar": "High",
        "smoking": "Yes",
        "alcohol": "Yes",
        "physicalActivity": "Low",
        "symptoms": {"chestPain": False, "shortnessOfBreath": False, "dizziness": False}
    }
]

def seed_db():
    print("Connecting to MongoDB...")
    try:
        client = MongoClient(MONGO_URI)
        db = client.get_default_database() if client.get_default_database().name else client['cardioassist']
    except Exception as e:
        print(f"Failed to connect: {e}")
        return

    users_col = db.users
    patients_col = db.patients
    assessments_col = db.assessments

    print("Clearing existing patients for fresh seed...")
    users_col.delete_many({"role": "patient"})
    patients_col.delete_many({})
    assessments_col.delete_many({})

    for p_data in PATIENTS:
        print(f"\nSeeding patient: {p_data['name']}")
        
        patient_id = str(uuid.uuid4())
        
        # Insert into users (auth)
        # Note: Ideally password should be hashed with werkzeug, but we bypass auth logic directly for the script
        from werkzeug.security import generate_password_hash
        hashed_pw = generate_password_hash(p_data["password"])
        
        users_col.insert_one({
            "_id": patient_id,
            "email": p_data["email"],
            "password": hashed_pw,
            "role": "patient",
            "name": p_data["name"],
            "created_at": datetime.datetime.utcnow()
        })
        
        # Prepare ML Input (same as assessment_routes.py)
        if '/' in p_data['bloodPressure']:
            sys, dia = map(float, p_data['bloodPressure'].split('/'))
        else:
            sys, dia = 120.0, 80.0
            
        ml_input = {
            'age': float(p_data['age']),
            'gender': 1.0 if p_data['gender'].lower() == 'male' else 0.0,
            'height': float(p_data['height']),
            'weight': float(p_data['weight']),
            'systolic_bp': sys,
            'diastolic_bp': dia,
            'cholesterol': 1.0 if 'normal' in p_data['cholesterol'].lower() else (3.0 if 'high' in p_data['cholesterol'].lower() else 2.0),
            'glucose': 1.0 if 'normal' in p_data['bloodSugar'].lower() else (3.0 if 'high' in p_data['bloodSugar'].lower() else 2.0),
            'smoke': 1.0 if 'yes' in p_data['smoking'].lower() else 0.0,
            'alco': 1.0 if 'yes' in p_data['alcohol'].lower() else 0.0,
            'active': 1.0 if 'moderate' in p_data['physicalActivity'].lower() or 'high' in p_data['physicalActivity'].lower() else 0.0
        }
        
        print(f" -> Prepared ML Input: {ml_input}")
        
        # 1. ACTUAL XGBoost Prediction
        prediction_res = predict_risk(ml_input)
        if not prediction_res['success']:
            print(f" -> ML Pipeline Failed: {prediction_res.get('error')}")
            continue
            
        # 2. ACTUAL SHAP Explanation
        shap_res = generate_explanation(prediction_res['scaled_input'])
        
        # 3. Concern Detection
        concerns = detect_concerns(ml_input, p_data.get('symptoms', {}))
        
        # 4. Case Priority
        priority = calculate_priority(prediction_res['riskLevel'], concerns)
        
        # Save Assessment
        assessment_id = str(uuid.uuid4())
        assessment_doc = {
            "_id": assessment_id,
            "patient_id": patient_id,
            "date": datetime.datetime.utcnow(),
            "input_data": p_data,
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
        assessments_col.insert_one(assessment_doc)
        
        # Save Patient Profile
        patients_col.insert_one({
            "_id": patient_id,
            "name": p_data["name"],
            "email": p_data["email"],
            "age": p_data["age"],
            "gender": p_data["gender"],
            "riskLevel": prediction_res['riskLevel'],
            "riskScore": prediction_res['riskScore'],
            "reviewStatus": "Pending",
            "doctorReview": "Pending",
            "last_assessment_date": datetime.datetime.utcnow()
        })
        
        print(f" -> Success! Risk Level: {prediction_res['riskLevel']} | Score: {prediction_res['riskScore']}")

    print("\nSeeding complete! You can now log into the doctor portal to view these synthetic patients.")

if __name__ == "__main__":
    seed_db()
