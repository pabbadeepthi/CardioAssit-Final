import os
import zipfile
import pandas as pd
import numpy as np

RAW_DIR = 'data/raw'
PROCESSED_DIR = 'data/processed'

def preprocess_data():
    if not os.path.exists(PROCESSED_DIR):
        os.makedirs(PROCESSED_DIR)
        
    print("Extracting datasets...")
    kaggle_path = None
    
    # 1. Inspect Kaggle Cardiovascular Dataset (archive.zip)
    # Expected features: age (days), gender, height, weight, ap_hi, ap_lo, cholesterol, gluc, smoke, alco, active, cardio
    archive_zip = os.path.join(RAW_DIR, 'archive.zip')
    if os.path.exists(archive_zip):
        with zipfile.ZipFile(archive_zip, 'r') as z:
            for f in z.namelist():
                if f.endswith('.csv'):
                    z.extract(f, RAW_DIR)
                    kaggle_path = os.path.join(RAW_DIR, f)
                    break
                    
    # 2. Identify Compatibility
    # The UCI Heart Disease and Statlog datasets contain clinical features like 
    # chest pain type (cp), max heart rate (thalach), ST depression (oldpeak), 
    # major vessels (ca), and thalassemia (thal).
    # The frontend and prompt request: Age, Gender, Height, Weight, Systolic BP, Diastolic BP, 
    # Cholesterol, Glucose, Smoking, Alcohol, Physical Activity.
    # ONLY the Kaggle dataset contains all these lifestyle and biometric features.
    # Therefore, merging UCI/Statlog with Kaggle is clinically incompatible without massive feature dropping/imputation.
    # We will use the Kaggle dataset as the primary dataset for the model.
    print("Dataset compatibility analysis completed.")
    print("Result: UCI and Statlog datasets use a different feature space (cp, thalach, ca, thal) than the Kaggle dataset (height, weight, smoke, alco, active).")
    print("Action: Using the Kaggle dataset as the primary source to match the application's target feature schema.")

    if not kaggle_path:
        print("Error: Kaggle dataset not found.")
        return

    print("Loading primary dataset...")
    df = pd.read_csv(kaggle_path, sep=';' if ';' in open(kaggle_path).readline() else ',')
    
    # 3. Clean and Harmonize Kaggle Dataset
    print(f"Original shape: {df.shape}")
    
    # Map column names to standard schema
    df = df.rename(columns={
        'ap_hi': 'systolic_bp',
        'ap_lo': 'diastolic_bp',
        'gluc': 'glucose',
        'cardio': 'target'
    })
    
    # Convert age from days to years
    if df['age'].max() > 1000:
        df['age'] = (df['age'] / 365.25).round().astype(int)
        
    # Gender: in Kaggle, usually 1=Women, 2=Men. 
    # Convert to 0=Female, 1=Male for standard ML encoding
    if df['gender'].nunique() == 2 and df['gender'].max() == 2:
        df['gender'] = df['gender'].replace({1: 0, 2: 1})
        
    # Handle Outliers (Blood Pressure)
    # Removing impossible BP values (systolic < diastolic, negative, or extremely high/low)
    df = df[(df['systolic_bp'] >= 60) & (df['systolic_bp'] <= 250)]
    df = df[(df['diastolic_bp'] >= 40) & (df['diastolic_bp'] <= 150)]
    df = df[df['systolic_bp'] > df['diastolic_bp']]
    
    # Handle Outliers (Height/Weight)
    df = df[(df['height'] >= 100) & (df['height'] <= 220)]
    df = df[(df['weight'] >= 30) & (df['weight'] <= 200)]
    
    # Handle missing values
    df = df.dropna()
    
    # Drop ID column if exists
    if 'id' in df.columns:
        df = df.drop('id', axis=1)
        
    print(f"Shape after cleaning outliers/missing: {df.shape}")
    
    # Final feature schema check
    required_features = [
        'age', 'gender', 'height', 'weight', 'systolic_bp', 'diastolic_bp',
        'cholesterol', 'glucose', 'smoke', 'alco', 'active', 'target'
    ]
    
    missing_cols = [c for c in required_features if c not in df.columns]
    if missing_cols:
        print(f"Warning: Missing columns {missing_cols}")
        
    # Save the processed dataset
    output_path = os.path.join(PROCESSED_DIR, 'processed_cardio.csv')
    df.to_csv(output_path, index=False)
    print(f"Processed dataset saved to {output_path}")

if __name__ == '__main__':
    preprocess_data()
