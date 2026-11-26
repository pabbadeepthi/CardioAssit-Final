import os
import json
import pandas as pd
import numpy as np
import joblib
from sklearn.model_selection import StratifiedKFold
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier
from xgboost import XGBClassifier
from imblearn.over_sampling import SMOTE
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score, confusion_matrix, roc_auc_score, roc_curve

PROCESSED_DATA_PATH = '../data/processed/processed_cardio.csv'
SAVED_MODELS_DIR = 'saved_models'
METRICS_PATH = 'metrics.json'

def evaluate_fold(y_true, y_pred, y_prob):
    cm = confusion_matrix(y_true, y_pred)
    tn, fp, fn, tp = cm.ravel()
    specificity = tn / (tn + fp) if (tn + fp) > 0 else 0
    
    return {
        'accuracy': accuracy_score(y_true, y_pred),
        'precision': precision_score(y_true, y_pred, zero_division=0),
        'recall': recall_score(y_true, y_pred, zero_division=0),
        'f1': f1_score(y_true, y_pred, zero_division=0),
        'specificity': specificity,
        'roc_auc': roc_auc_score(y_true, y_prob),
        'cm': cm.tolist()
    }

def train_and_compare():
    if not os.path.exists(SAVED_MODELS_DIR):
        os.makedirs(SAVED_MODELS_DIR)

    current_dir = os.path.dirname(os.path.abspath(__file__))
    data_path = os.path.join(current_dir, PROCESSED_DATA_PATH)
    
    if not os.path.exists(data_path):
        print(f"Data not found at {data_path}. Run data_preprocessing.py first.")
        return

    print("Loading processed data...")
    df = pd.read_csv(data_path)
    X = df.drop('target', axis=1)
    y = df['target']
    
    features = X.columns.tolist()

    models = {
        'Logistic Regression': LogisticRegression(max_iter=1000, random_state=42),
        'Random Forest': RandomForestClassifier(n_estimators=100, random_state=42),
        'Gradient Boosting': GradientBoostingClassifier(n_estimators=100, random_state=42),
        'XGBoost': XGBClassifier(use_label_encoder=False, eval_metric='logloss', random_state=42)
    }

    skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    
    # Store aggregated metrics
    results = {name: [] for name in models.keys()}
    
    print("Starting 5-fold Stratified Cross-Validation...")
    fold = 1
    for train_idx, test_idx in skf.split(X, y):
        print(f"--- Fold {fold} ---")
        X_train_fold, X_test_fold = X.iloc[train_idx], X.iloc[test_idx]
        y_train_fold, y_test_fold = y.iloc[train_idx], y.iloc[test_idx]
        
        # Scale
        scaler = StandardScaler()
        X_train_scaled = scaler.fit_transform(X_train_fold)
        X_test_scaled = scaler.transform(X_test_fold)
        
        # SMOTE on training fold ONLY
        smote = SMOTE(random_state=42)
        X_train_resampled, y_train_resampled = smote.fit_resample(X_train_scaled, y_train_fold)
        
        for name, model in models.items():
            model.fit(X_train_resampled, y_train_resampled)
            y_pred = model.predict(X_test_scaled)
            y_prob = model.predict_proba(X_test_scaled)[:, 1]
            
            metrics = evaluate_fold(y_test_fold, y_pred, y_prob)
            results[name].append(metrics)
            
        fold += 1

    # Average the metrics
    final_results = {}
    for name, metrics_list in results.items():
        avg_metrics = {
            'accuracy': np.mean([m['accuracy'] for m in metrics_list]),
            'precision': np.mean([m['precision'] for m in metrics_list]),
            'recall': np.mean([m['recall'] for m in metrics_list]),
            'f1': np.mean([m['f1'] for m in metrics_list]),
            'specificity': np.mean([m['specificity'] for m in metrics_list]),
            'roc_auc': np.mean([m['roc_auc'] for m in metrics_list]),
            'cm': np.sum([m['cm'] for m in metrics_list], axis=0).tolist() # sum confusion matrices across folds
        }
        final_results[name] = avg_metrics
        print(f"Results for {name}: {avg_metrics}")

    # Generate full ROC curve data for XGBoost (on one test set split for frontend display)
    train_idx, test_idx = next(iter(StratifiedKFold(n_splits=5, shuffle=True, random_state=42).split(X, y)))
    X_train, X_test = X.iloc[train_idx], X.iloc[test_idx]
    y_train, y_test = y.iloc[train_idx], y.iloc[test_idx]
    scaler_full = StandardScaler()
    X_train_s = scaler_full.fit_transform(X_train)
    X_test_s = scaler_full.transform(X_test)
    
    smote_full = SMOTE(random_state=42)
    X_train_res, y_train_res = smote_full.fit_resample(X_train_s, y_train)
    
    xgb_model = XGBClassifier(use_label_encoder=False, eval_metric='logloss', random_state=42)
    xgb_model.fit(X_train_res, y_train_res)
    
    y_prob_xgb = xgb_model.predict_proba(X_test_s)[:, 1]
    fpr, tpr, _ = roc_curve(y_test, y_prob_xgb)
    
    # Sub-sample ROC curve points to avoid massive JSON
    roc_data = {
        'fpr': fpr[::5].tolist() if len(fpr) > 100 else fpr.tolist(),
        'tpr': tpr[::5].tolist() if len(tpr) > 100 else tpr.tolist()
    }
    
    metrics_path_out = os.path.join(current_dir, METRICS_PATH)
    with open(metrics_path_out, 'w') as f:
        json.dump({
            'models': final_results,
            'xgboost_roc': roc_data,
            'features': features
        }, f, indent=4)
    print(f"Metrics saved to {metrics_path_out}")

    # Final Training on ALL Data for Production Model (XGBoost)
    print("Training final production XGBoost model on entire dataset...")
    scaler_prod = StandardScaler()
    X_scaled = scaler_prod.fit_transform(X)
    
    smote_prod = SMOTE(random_state=42)
    X_resampled, y_resampled = smote_prod.fit_resample(X_scaled, y)
    
    prod_model = XGBClassifier(use_label_encoder=False, eval_metric='logloss', random_state=42)
    prod_model.fit(X_resampled, y_resampled)
    
    joblib.dump(scaler_prod, os.path.join(current_dir, SAVED_MODELS_DIR, 'scaler.joblib'))
    joblib.dump(prod_model, os.path.join(current_dir, SAVED_MODELS_DIR, 'xgboost_model.joblib'))
    
    # Save the feature names
    with open(os.path.join(current_dir, SAVED_MODELS_DIR, 'features.json'), 'w') as f:
        json.dump(features, f)

    print("Final model and scaler saved successfully.")

if __name__ == '__main__':
    train_and_compare()
