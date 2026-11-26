"""
CardioAssist - Administrator Doctor Account Provisioning CLI
Allows clinic administrators to securely provision doctor accounts without exposing
registration to public endpoints.

Usage:
    python create_doctor.py --name "Dr. Full Name" --email "doctor@clinic.com" --password "SecurePass123" --specialty "Cardiologist"
Or run interactively:
    python create_doctor.py
"""

import sys
import os
import argparse
import getpass
import uuid
import datetime
from werkzeug.security import generate_password_hash

# Ensure backend root is in sys.path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from database.db import get_users_collection

def create_doctor(name, email, password, specialty="Cardiologist"):
    name = (name or '').strip()
    email = (email or '').strip().lower()
    password = password or ''
    specialty = (specialty or 'Cardiologist').strip()

    if not name or not email or not password:
        print("[ERROR] Name, email, and password are required.")
        return False

    if len(password) < 6:
        print("[ERROR] Password must be at least 6 characters long.")
        return False

    users = get_users_collection()
    if users is None:
        print("[ERROR] Could not connect to MongoDB database.")
        return False

    existing = users.find_one({"email": email})
    if existing:
        print(f"[ERROR] An account with email '{email}' already exists.")
        return False

    doc_id = str(uuid.uuid4())
    hashed = generate_password_hash(password)

    doctor_doc = {
        "_id": doc_id,
        "name": name,
        "email": email,
        "password": hashed,
        "role": "doctor",
        "specialty": specialty,
        "created_at": datetime.datetime.utcnow()
    }

    users.insert_one(doctor_doc)
    print(f"[SUCCESS] Doctor account created successfully!")
    print(f"  ID:        {doc_id}")
    print(f"  Name:      {name}")
    print(f"  Email:     {email}")
    print(f"  Specialty: {specialty}")
    return True

def main():
    parser = argparse.ArgumentParser(description="Securely provision CardioAssist doctor accounts.")
    parser.add_argument("--name", help="Doctor's full name (e.g. 'Dr. Priya Sharma')")
    parser.add_argument("--email", help="Doctor's professional email")
    parser.add_argument("--password", help="Account password (min 6 chars)")
    parser.add_argument("--specialty", default="Cardiologist", help="Medical specialty")

    args = parser.parse_args()

    name = args.name
    email = args.email
    password = args.password
    specialty = args.specialty

    if not name or not email or not password:
        print("--- CardioAssist Doctor Account Provisioning ---")
        if not name:
            name = input("Doctor Full Name: ").strip()
        if not email:
            email = input("Email: ").strip()
        if not specialty:
            specialty = input("Specialty [Cardiologist]: ").strip() or "Cardiologist"
        if not password:
            password = getpass.getpass("Password: ")

    success = create_doctor(name, email, password, specialty)
    sys.exit(0 if success else 1)

if __name__ == "__main__":
    main()
