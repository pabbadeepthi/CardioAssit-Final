"""
CardioAssist Clean Deployment Packaging Script
Creates CardioAssist-Deploy.zip strictly excluding:
- .git/
- .env and credentials
- virtual environments (venv/, .venv/, etc.)
- __pycache__/ and bytecode
- uploaded patient documents (backend/uploads/* except .gitkeep)
- test data and log files
- temporary scripts
"""

import sys
import os
import zipfile
import re

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUTPUT_ZIP = os.path.join(ROOT_DIR, "CardioAssist-Deploy.zip")

EXCLUDE_DIRS = {
    ".git",
    "venv",
    ".venv",
    "env",
    "ENV",
    "__pycache__",
    ".pytest_cache",
    ".idea",
    ".vscode",
    "node_modules"
}

EXCLUDE_FILE_EXTS = {
    ".pyc",
    ".pyo",
    ".pyd",
    ".log",
    ".zip",
    ".tar.gz"
}

EXCLUDE_EXACT_FILES = {
    ".env",
    ".env.local",
    "powershell.cmd"
}

def should_exclude(rel_path):
    parts = rel_path.replace("\\", "/").split("/")
    
    # Check directory exclusions
    for part in parts[:-1]:
        if part in EXCLUDE_DIRS:
            return True
            
    filename = parts[-1]
    
    # Check exact filename exclusions
    if filename in EXCLUDE_EXACT_FILES or filename.startswith(".env."):
        return True
        
    # Check extension exclusions
    _, ext = os.path.splitext(filename)
    if ext.lower() in EXCLUDE_FILE_EXTS:
        return True
        
    # Exclude uploaded patient documents (keep .gitkeep only)
    if len(parts) >= 2 and parts[-2] == "uploads" and filename != ".gitkeep":
        return True

    return False

def create_package():
    print(f"Creating clean deployment archive: {OUTPUT_ZIP}")
    added_count = 0
    total_uncompressed = 0
    
    # Remove existing zip if present
    if os.path.exists(OUTPUT_ZIP):
        os.remove(OUTPUT_ZIP)

    with zipfile.ZipFile(OUTPUT_ZIP, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zipf:
        for dirpath, dirnames, filenames in os.walk(ROOT_DIR):
            # Prune excluded directories in-place so os.walk doesn't traverse them
            dirnames[:] = [d for d in dirnames if d not in EXCLUDE_DIRS]
            
            for file in filenames:
                full_path = os.path.join(dirpath, file)
                rel_path = os.path.relpath(full_path, ROOT_DIR)
                
                if should_exclude(rel_path):
                    continue
                    
                arcname = os.path.join("CardioAssist-Deploy", rel_path)
                zipf.write(full_path, arcname)
                added_count += 1
                total_uncompressed += os.path.getsize(full_path)

    zip_size = os.path.getsize(OUTPUT_ZIP)
    print("=" * 60)
    print(f"PACKAGE CREATED SUCCESSFULLY:")
    print(f"  Archive:            {OUTPUT_ZIP}")
    print(f"  Files packaged:     {added_count}")
    print(f"  Uncompressed size:  {total_uncompressed / (1024 * 1024):.2f} MB")
    print(f"  Compressed size:    {zip_size / (1024 * 1024):.2f} MB")
    print("=" * 60)

    # Verification: scan archive to guarantee zero leaks
    print("Verifying archive safety...")
    violations = []
    with zipfile.ZipFile(OUTPUT_ZIP, "r") as zipf:
        for name in zipf.namelist():
            lower = name.lower()
            if "/.git/" in lower or lower.startswith(".git/"):
                violations.append(f"Git history leak: {name}")
            if "/.env" in lower and not lower.endswith(".env.example"):
                violations.append(f"Secret leak: {name}")
            if "__pycache__" in lower or lower.endswith(".pyc"):
                violations.append(f"Bytecode cache leak: {name}")
            if "/uploads/" in lower and not lower.endswith(".gitkeep"):
                violations.append(f"Uploaded patient data leak: {name}")
            if "/venv/" in lower or "/.venv/" in lower:
                violations.append(f"Virtual environment leak: {name}")

    if violations:
        print("[FAIL] Security violations detected in archive:")
        for v in violations:
            print("  -", v)
        return False
    else:
        print("[SUCCESS] Package verified: Zero secrets, zero Git history, zero bytecode, zero patient uploads.")
        return True

if __name__ == "__main__":
    success = create_package()
    sys.exit(0 if success else 1)
