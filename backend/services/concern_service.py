def detect_concerns(health_data, symptoms):
    """
    Identifies potentially concerning clinical values and symptoms.
    This does NOT modify the XGBoost risk prediction, it only flags parameters.
    """
    concerns = []
    
    # Blood Pressure Rules
    sys_bp = float(health_data.get('systolic_bp', 0))
    dia_bp = float(health_data.get('diastolic_bp', 0))
    
    if sys_bp > 140 or dia_bp > 90:
        concerns.append("Elevated blood pressure (hypertension stage 2 range) requires clinical review.")
    elif sys_bp > 130 or dia_bp > 80:
        concerns.append("Blood pressure is elevated (hypertension stage 1 range).")
        
    # Cholesterol Rules
    chol = health_data.get('cholesterol', '')
    if chol == 3.0 or 'high' in str(chol).lower() or 'well above normal' in str(chol).lower():
        concerns.append("Cholesterol levels are significantly elevated.")
        
    # Glucose/Blood Sugar Rules
    gluc = health_data.get('glucose', health_data.get('bloodSugar', ''))
    if gluc == 3.0 or 'high' in str(gluc).lower() or 'well above normal' in str(gluc).lower():
        concerns.append("Blood sugar levels are significantly elevated.")
        
    # Symptoms
    if symptoms:
        if symptoms.get('chestDiscomfort'):
            concerns.append("Patient reports chest discomfort - immediate review recommended.")
        if symptoms.get('shortnessOfBreath'):
            concerns.append("Patient reports shortness of breath.")
        if symptoms.get('palpitations'):
            concerns.append("Patient reports palpitations.")
            
    # Conflicting data checks
    if sys_bp < dia_bp:
        concerns.append("Data quality warning: Systolic BP is lower than Diastolic BP. Re-check required.")
        
    return concerns
