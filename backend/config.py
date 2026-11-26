import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    """Base configuration for CardioAssist."""
    # Database
    DATABASE_URL = os.getenv('DATABASE_URL', 'mongodb://localhost:27017/cardioassist_app')

    # Security
    JWT_SECRET = os.getenv('JWT_SECRET', 'replace_with_strong_random_secret_in_production')
    JWT_EXPIRATION_HOURS = int(os.getenv('JWT_EXPIRATION_HOURS', '24'))
    ADMIN_API_KEY = os.getenv('ADMIN_API_KEY', '')

    # Environment
    FLASK_ENV = os.getenv('FLASK_ENV', 'development').lower()
    IS_PRODUCTION = FLASK_ENV == 'production' or bool(os.getenv('RENDER'))
    DEBUG = os.getenv('FLASK_DEBUG', 'false').lower() in ('true', '1') and not IS_PRODUCTION
    PORT = int(os.getenv('PORT', '5005'))

    # Startup Seeding
    AUTO_SEED = os.getenv('AUTO_SEED', 'false').lower() in ('true', '1')

    # Storage Backend Configuration: 'mongodb_gridfs', 'r2', or 'disk'
    STORAGE_BACKEND = os.getenv('STORAGE_BACKEND', '').strip().lower()

    # Cloudflare R2 / S3 Object Storage (Persistent Reports)
    R2_ACCOUNT_ID = os.getenv('R2_ACCOUNT_ID', '')
    R2_ACCESS_KEY_ID = os.getenv('R2_ACCESS_KEY_ID', '')
    R2_SECRET_ACCESS_KEY = os.getenv('R2_SECRET_ACCESS_KEY', '')
    R2_BUCKET_NAME = os.getenv('R2_BUCKET_NAME', '')

    # Version / Commit metadata
    COMMIT_HASH = os.getenv('RENDER_GIT_COMMIT', 'local')

    @classmethod
    def get_cors_origins(cls):
        """Returns list of allowed origins or '*'."""
        raw = os.getenv('CORS_ORIGINS', '')
        if cls.IS_PRODUCTION:
            if not raw or raw.strip() == '*':
                raise RuntimeError(
                    "CRITICAL SECURITY CONFIGURATION ERROR: Wildcard CORS ('*') is not allowed in production mode. "
                    "Please configure explicit origins in CORS_ORIGINS (e.g. 'https://cardioassist.pages.dev')."
                )
            return [orig.strip() for orig in raw.split(',') if orig.strip()]
        else:
            if raw and raw.strip() != '*':
                return [orig.strip() for orig in raw.split(',') if orig.strip()]
            return '*'

class DevelopmentConfig(Config):
    DEBUG = True
    IS_PRODUCTION = False

class ProductionConfig(Config):
    DEBUG = False
    IS_PRODUCTION = True

def get_config():
    flask_env = os.getenv('FLASK_ENV', 'development').lower()
    if flask_env == 'production' or os.getenv('RENDER'):
        return ProductionConfig()
    return DevelopmentConfig()
