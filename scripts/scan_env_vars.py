import os
import re

pattern = re.compile(r'os\.(?:getenv|environ(?:\.get)?)\s*\(\s*[\'\"]([^\'\"]+)[\'\"]')
found = {}

for root, _, files in os.walk('backend'):
    if 'venv' in root or '__pycache__' in root:
        continue
    for f in files:
        if f.endswith('.py'):
            p = os.path.join(root, f)
            with open(p, encoding='utf-8', errors='ignore') as fp:
                content = fp.read()
            for m in pattern.findall(content):
                found.setdefault(m, []).append(p)

print("Environment variables found in backend code:")
for k in sorted(found.keys()):
    files = sorted(list(set(found[k])))
    print(f"  {k} (used in {len(files)} files: {', '.join(os.path.basename(x) for x in files)})")
