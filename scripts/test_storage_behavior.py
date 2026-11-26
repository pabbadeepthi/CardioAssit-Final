import os
import sys

sys.path.insert(0, 'backend')
import services.storage_service as ss

# 1. Dev check
os.environ['FLASK_ENV'] = 'development'
os.environ.pop('RENDER', None)
ss._storage_instance = None
s = ss.get_storage()
print("Dev storage:", type(s).__name__)
assert isinstance(s, ss.DiskStorage)

# 2. Prod check without R2 or persistent disk
ss._storage_instance = None
os.environ['FLASK_ENV'] = 'production'
os.environ['RENDER'] = 'true'
for k in ['R2_ACCOUNT_ID', 'R2_ACCESS_KEY_ID', 'R2_SECRET_ACCESS_KEY', 'R2_BUCKET_NAME', 'PERSISTENT_DISK_PATH', 'ALLOW_DISK_STORAGE_IN_PRODUCTION']:
    os.environ.pop(k, None)

try:
    ss.get_storage()
    print("FAIL: Prod storage did not raise!")
    sys.exit(1)
except RuntimeError as e:
    print("PASS: Prod storage raised as expected:")
    print(" ", str(e)[:90] + "...")

# 3. Prod check with ALLOW_DISK_STORAGE_IN_PRODUCTION=true (e.g. Render Starter persistent disk)
ss._storage_instance = None
os.environ['ALLOW_DISK_STORAGE_IN_PRODUCTION'] = 'true'
s_disk = ss.get_storage()
print("PASS: Prod with persistent disk allowed:", type(s_disk).__name__)

print("All storage service checks passed!")
