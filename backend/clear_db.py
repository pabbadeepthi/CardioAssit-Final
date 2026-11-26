import os
from pymongo import MongoClient
from dotenv import load_dotenv

load_dotenv()

MONGO_URI = os.getenv('DATABASE_URL', 'mongodb://localhost:27017/cardioassist_app')

try:
    client = MongoClient(MONGO_URI)
    db = client.get_default_database() if client.get_default_database().name else client['cardioassist']
    
    # Delete all patients, users, and assessments
    db.users.delete_many({})
    db.patients.delete_many({})
    db.assessments.delete_many({})
    
    print("Successfully deleted all sample patients, users, and assessments from the database!")
except Exception as e:
    print(f"Error connecting to MongoDB: {e}")
