import os
from pymongo import MongoClient
from dotenv import load_dotenv

load_dotenv()

MONGO_URI = os.getenv('DATABASE_URL', 'mongodb://localhost:27017/cardioassist_app')

client = None
db = None

try:
    client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=5000)
    try:
        db = client.get_default_database()
        if db is None or not getattr(db, 'name', None):
            db = client['cardioassist_app']
    except Exception:
        db = client['cardioassist_app']
except Exception as e:
    print(f"Warning: Failed to connect to MongoDB: {e}")
    db = None

if os.getenv('FLASK_ENV', 'development').lower() == 'production' and db is None:
    raise RuntimeError("CRITICAL: Failed to connect to MongoDB database in production. Verify DATABASE_URL.")

def ping_database():
    """
    Checks if MongoDB connection is active by pinging admin database.
    Returns (True, "MongoDB connected successfully") or (False, error_message).
    """
    if client is None or db is None:
        return False, "Database client is not initialized"
    try:
        client.admin.command('ping')
        return True, "MongoDB connected successfully"
    except Exception as e:
        return False, str(e)

def get_db():
    return db

# Collections
def get_users_collection():
    return db.users if db is not None else None

def get_patients_collection():
    return db.patients if db is not None else None

def get_assessments_collection():
    return db.assessments if db is not None else None

def get_followups_collection():
    return db.followups if db is not None else None

def get_reports_collection():
    return db.reports if db is not None else None

def get_doctor_notes_collection():
    return db.doctor_notes if db is not None else None

def get_revoked_tokens_collection():
    return db.revoked_tokens if db is not None else None

_gridfs_instance = None

def get_gridfs():
    """Returns GridFS instance connected to the active MongoDB database."""
    global _gridfs_instance
    if _gridfs_instance is not None:
        return _gridfs_instance
    if db is not None:
        import gridfs
        _gridfs_instance = gridfs.GridFS(db)
        return _gridfs_instance
    return None
