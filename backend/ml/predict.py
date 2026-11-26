import os
import json
import joblib
import pandas as pd

SAVED_MODELS_DIR = 'saved_models'

def load_model_and_scaler():
    current_dir = os.path.dirname(os.path.abspath(__file__))
    model_path = os.path.join(current_dir, SAVED_MODELS_DIR, 'xgboost_model.joblib')
    scaler_path = os.path.join(current_dir, SAVED_MODELS_DIR, 'scaler.joblib')
    features_path = os.path.join(current_dir, SAVED_MODELS_DIR, 'features.json')

    if not os.path.exists(model_path) or not os.path.exists(scaler_path):
        raise FileNotFoundError("Model or scaler not found. Run train_models.py first.")
        
    model = joblib.load(model_path)
    scaler = joblib.load(scaler_path)
    
    with open(features_path, 'r') as f:
        features = json.load(f)
        
    return model, scaler, features

def get_risk_category(probability):
    # Provisional thresholds (not clinically validated)
    # Low: 0-33%, Moderate: 34-66%, High: 67-100%
    if probability <= 0.33:
        return 'Low'
    elif probability <= 0.66:
        return 'Moderate'
    else:
        return 'High'

def predict_risk(input_data_dict):
    """
    input_data_dict must match the expected features:
    age, gender, height, weight, systolic_bp, diastolic_bp, cholesterol, glucose, smoke, alco, active
    """
    try:
        model, scaler, feature_names = load_model_and_scaler()
    except Exception as e:
        return {"success": False, "error": str(e)}
        
    try:
        # Create a DataFrame for the input
        df_input = pd.DataFrame([input_data_dict])
        
        # Ensure all required features are present and in the correct order
        for f in feature_names:
            if f not in df_input.columns:
                return {"success": False, "error": f"Missing required feature: {f}"}
                
        df_input = df_input[feature_names]
        
        # Scale
        X_scaled = scaler.transform(df_input)
        
        # Predict probability
        prob = float(model.predict_proba(X_scaled)[0, 1])
        score_percent = int(round(prob * 100))
        
        risk_level = get_risk_category(prob)
        
        return {
            "success": True,
            "riskScore": score_percent,
            "riskLevel": risk_level,
            "probability": prob,
            "scaled_input": X_scaled # Useful for SHAP
        }
    except Exception as e:
        return {"success": False, "error": str(e)}
