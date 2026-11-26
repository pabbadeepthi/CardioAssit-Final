import os
import shap
import numpy as np
from ml.predict import load_model_and_scaler

def generate_explanation(scaled_input):
    """
    Generates SHAP explanation for a single prediction.
    scaled_input: numpy array of shape (1, num_features)
    """
    try:
        model, _, feature_names = load_model_and_scaler()
    except Exception as e:
        return {"success": False, "error": "Model not loaded"}

    try:
        # TreeExplainer is fast for XGBoost
        explainer = shap.TreeExplainer(model)
        shap_values = explainer.shap_values(scaled_input)
        
        # shap_values is a list for multi-class, but for binary classification with XGBoost 
        # it usually returns a numpy array of shape (1, num_features)
        if isinstance(shap_values, list):
            shap_values = shap_values[1] # Take positive class
            
        contributions = []
        for i, feature in enumerate(feature_names):
            val = float(shap_values[0, i])
            pretty_name = feature.replace('_', ' ').title().replace('Bp', 'BP')
            level_str = "Increases Risk" if val > 0 else "Protective / Lowers"
            contributions.append({
                "feature": feature,
                "factor": pretty_name,
                "contribution": round(val, 3),
                "level": f"{level_str} ({'+' if val > 0 else ''}{round(val, 2)})",
                "direction": "increases risk" if val > 0 else "decreases risk"
            })
            
        # Sort by absolute contribution to find the top factors
        contributions = sorted(contributions, key=lambda x: abs(x['contribution']), reverse=True)
        
        return {
            "success": True,
            "factors": contributions[:5], # Top 5 factors
            "all_factors": contributions
        }
    except Exception as e:
        return {"success": False, "error": str(e)}
