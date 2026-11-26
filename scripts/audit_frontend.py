import os
import re

FRONTEND_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "frontend")

print("=" * 70)
print("FRONTEND AUDIT")
print("=" * 70)

# 1. Scan for localhost references
print("\n[1] Scanning all frontend files for 'localhost' or '127.0.0.1':")
localhost_refs = []
for root, _, files in os.walk(FRONTEND_DIR):
    for f in files:
        if f.endswith(('.html', '.js', '.css')):
            path = os.path.join(root, f)
            rel = os.path.relpath(path, FRONTEND_DIR)
            with open(path, 'r', encoding='utf-8', errors='ignore') as fp:
                for line_no, line in enumerate(fp, 1):
                    if 'localhost' in line or '127.0.0.1' in line:
                        localhost_refs.append((rel, line_no, line.strip()))

if localhost_refs:
    for rel, line_no, line in localhost_refs:
        print(f"  {rel}:{line_no} -> {line}")
else:
    print("  None found!")

# 2. Check HTML script order
print("\n[2] Checking script load order in all HTML files:")
html_files = []
for root, _, files in os.walk(FRONTEND_DIR):
    for f in files:
        if f.endswith('.html'):
            html_files.append(os.path.join(root, f))

order_ok = True
for hp in sorted(html_files):
    rel = os.path.relpath(hp, FRONTEND_DIR)
    content = open(hp, encoding='utf-8').read()
    
    cfg_idx = content.find('config.js')
    main_idx = content.find('main.js')
    
    if cfg_idx == -1 and main_idx == -1:
        print(f"  [SKIP] {rel}: No script tags")
    elif cfg_idx != -1 and main_idx != -1:
        if cfg_idx < main_idx:
            print(f"  [OK]   {rel}: config.js ({cfg_idx}) loaded before main.js ({main_idx})")
        else:
            print(f"  [FAIL] {rel}: main.js loaded BEFORE config.js!")
            order_ok = False
    elif main_idx != -1:
        print(f"  [FAIL] {rel}: main.js is loaded without config.js!")
        order_ok = False
    else:
        print(f"  [NOTE] {rel}: config.js loaded without main.js")

# 3. Check Cloudflare redirects and headers
print("\n[3] Checking Cloudflare Pages configuration files:")
redirects_path = os.path.join(FRONTEND_DIR, "_redirects")
headers_path = os.path.join(FRONTEND_DIR, "_headers")

print(f"  _redirects exists: {os.path.exists(redirects_path)}")
if os.path.exists(redirects_path):
    lines = [l.strip() for l in open(redirects_path).readlines() if l.strip() and not l.startswith('#')]
    print(f"  _redirects active rules: {len(lines)}")

print(f"  _headers exists: {os.path.exists(headers_path)}")
if os.path.exists(headers_path):
    lines = [l.strip() for l in open(headers_path).readlines() if l.strip() and not l.startswith('#')]
    print(f"  _headers active rules: {len(lines)}")

print("\n" + "=" * 70)
