import os
from flask import Flask, jsonify, request
from flask_cors import CORS
from dotenv import load_dotenv

load_dotenv()

from config import get_config, Config

cfg = get_config()

# Import blueprints
from routes.auth_routes import auth_bp
from routes.assessment_routes import assessment_bp
from routes.doctor_routes import doctor_bp
from routes.patient_routes import patient_bp
from routes.followup_routes import followup_bp
from routes.report_routes import report_bp
from utils.auth_middleware import token_required

app = Flask(__name__)

# Determine environment configuration
IS_PRODUCTION = cfg.IS_PRODUCTION

# Configure CORS: Wildcard CORS is strictly forbidden in production
cors_origins = Config.get_cors_origins()

CORS(
    app,
    resources={r"/api/*": {"origins": cors_origins}},
    supports_credentials=True,
    allow_headers=["Content-Type", "Authorization", "X-Admin-Key"],
    methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"]
)

# Register Blueprints
app.register_blueprint(auth_bp, url_prefix='/api')
app.register_blueprint(assessment_bp, url_prefix='/api')
app.register_blueprint(doctor_bp, url_prefix='/api')
app.register_blueprint(patient_bp, url_prefix='/api')
app.register_blueprint(followup_bp, url_prefix='/api')
app.register_blueprint(report_bp, url_prefix='/api')

# Optional auto-seed on startup (disabled in production by default)
auto_seed = os.getenv('AUTO_SEED', 'false').lower() in ('true', '1')
if auto_seed:
    try:
        from database.seed_data import seed_all
        seed_result = seed_all()
        print("Startup seed status:", seed_result)
    except Exception as e:
        print(f"Warning: Auto-seeding encountered an error: {e}")

@app.route('/api/health', methods=['GET'])
def health_check():
    """
    Public health and readiness check endpoint for Render and uptime monitoring.
    Returns 200 OK when database and ML models are ready.
    Returns 503 Service Unavailable if database is unreachable.
    """
    from database.db import ping_database
    db_ok, db_msg = ping_database()

    ml_ok = False
    try:
        from ml.predict import load_model_and_scaler
        m, s, f = load_model_and_scaler()
        ml_ok = m is not None and s is not None and len(f) > 0
    except Exception as e:
        ml_ok = False

    status = "healthy" if (db_ok and ml_ok) else ("degraded" if ml_ok else "unhealthy")
    status_code = 200 if db_ok else 503

    return jsonify({
        "status": status,
        "database": "connected" if db_ok else f"disconnected: {db_msg}",
        "ml_model": "loaded" if ml_ok else "unavailable",
        "service": "CardioAssist API",
        "commit": cfg.COMMIT_HASH
    }), status_code

@app.route('/api/seed', methods=['POST'])
def trigger_seed():
    """
    Restricted database seeding endpoint.
    Strictly disabled in production. In development, requires valid X-Admin-Key header.
    Admin keys in URL query parameters are rejected.
    """
    if IS_PRODUCTION:
        return jsonify({
            "success": False,
            "message": "Database seeding endpoint is disabled in production. Use administrative CLI scripts."
        }), 403

    # Reject query parameter attempts explicitly
    if request.args.get('admin_key'):
        return jsonify({
            "success": False,
            "message": "Passing administrator credentials in URL query parameters is forbidden. Use X-Admin-Key header."
        }), 400

    admin_key = request.headers.get('X-Admin-Key')
    expected_key = os.getenv('ADMIN_API_KEY')
    
    if expected_key and admin_key != expected_key:
        return jsonify({
            "success": False, 
            "message": "Unauthorized. Invalid X-Admin-Key header."
        }), 403
        
    try:
        from database.seed_data import seed_all
        res = seed_all()
        return jsonify(res)
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500

@app.route('/api/model-analysis', methods=['GET'])
@token_required
def model_analysis(current_user):
    """Returns ML model comparison and validation metrics for authenticated users."""
    from ml.evaluate_models import get_evaluation_metrics
    return jsonify(get_evaluation_metrics())

if __name__ == '__main__':
    port = cfg.PORT
    debug = cfg.DEBUG
    app.run(host='0.0.0.0', port=port, debug=debug)
