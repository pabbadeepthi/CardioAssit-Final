
import os
from pymongo import MongoClient
from werkzeug.security import generate_password_hash
from dotenv import load_dotenv

load_dotenv()

MONGO_URI = os.getenv('DATABASE_URL', 'mongodb://localhost:27017/cardioassist_app')

def reset_password(email, new_plaintext_password):
    try:
        client = MongoClient(MONGO_URI)
        db = client.get_default_database() if client.get_default_database().name else client['cardioassist']
        
        users_col = db.users
        
        # Check if user exists
        user = users_col.find_one({"email": email})
        if not user:
            print(f"Error: No user found with email '{email}'")
            return
            
        # Hash the new password securely
        hashed_password = generate_password_hash(new_plaintext_password)
        
        # Update the database
        users_col.update_one(
            {"email": email},
            {"$set": {"password": hashed_password}}
        )
        
        print(f"Success! The password for '{email}' has been reset.")
        print(f"You can now log in using: {new_plaintext_password}")
        
    except Exception as e:
        print(f"Database error: {e}")

if __name__ == "__main__":
    print("--- CardioAssist Password Reset ---")
    target_email = input("Enter the user's email address: ").strip()
    new_pass = input("Enter the new password: ").strip()
    
    if target_email and new_pass:
        reset_password(target_email, new_pass)
    else:
        print("Email and password cannot be empty.")
