import os
import sys

sys.path.insert(0, 'backend')
import services.storage_service as ss

# 1. Dev check (defaults to DiskStorage)
os.environ['FLASK_ENV'] = 'development'
os.environ.pop('RENDER', None)
os.environ.pop('STORAGE_BACKEND', None)
ss.reset_storage()
s = ss.get_storage()
print("Dev default storage:", type(s).__name__)
assert isinstance(s, ss.DiskStorage)

# 2. GridFS check when STORAGE_BACKEND=mongodb_gridfs
ss.reset_storage()
os.environ['STORAGE_BACKEND'] = 'mongodb_gridfs'
s_grid = ss.get_storage()
print("GridFS storage activated:", type(s_grid).__name__)
assert isinstance(s_grid, ss.GridFSStorage)

# 3. Prod check without any persistent storage backend
ss.reset_storage()
os.environ['FLASK_ENV'] = 'production'
os.environ['RENDER'] = 'true'
for k in ['STORAGE_BACKEND', 'R2_ACCOUNT_ID', 'R2_ACCESS_KEY_ID', 'R2_SECRET_ACCESS_KEY', 'R2_BUCKET_NAME', 'PERSISTENT_DISK_PATH', 'ALLOW_DISK_STORAGE_IN_PRODUCTION']:
    os.environ.pop(k, None)

try:
    ss.get_storage()
    print("FAIL: Prod storage did not raise when persistent storage was missing!")
    sys.exit(1)
except RuntimeError as e:
    print("PASS: Prod storage raised as expected when persistent storage missing:")
    print(" ", str(e)[:90] + "...")

# 4. Prod check with STORAGE_BACKEND=mongodb_gridfs
ss.reset_storage()
os.environ['STORAGE_BACKEND'] = 'mongodb_gridfs'
s_prod_grid = ss.get_storage()
print("PASS: Prod with GridFS active:", type(s_prod_grid).__name__)
assert isinstance(s_prod_grid, ss.GridFSStorage)

# 5. Prod check with ALLOW_DISK_STORAGE_IN_PRODUCTION=true (e.g. Render Starter persistent disk)
ss.reset_storage()
os.environ.pop('STORAGE_BACKEND', None)
os.environ['ALLOW_DISK_STORAGE_IN_PRODUCTION'] = 'true'
s_disk = ss.get_storage()
print("PASS: Prod with persistent disk allowed:", type(s_disk).__name__)
assert isinstance(s_disk, ss.DiskStorage)

print("\nAll storage service behavior checks PASSED!")
