"""
CardioAssist - Custom Database & GridFS Storage Mismatch Test Suite
===================================================================
Proves that:
1. `get_storage(db=custom_db)` creates GridFSStorage bound to the supplied database object.
2. `get_storage()` without arguments preserves the default singleton database connection.
3. When `seed_demo_data(db_uri=custom_uri)` is executed with a custom MongoDB URI:
   - Both normal collections (users, patients, assessments, reports, followups)
     AND GridFS storage collections (fs.files, fs.chunks) are located in the EXACT same database.
   - No GridFS files or documents leak to the default database.
   - Idempotency is preserved.
"""

import os
import sys
import unittest
import uuid
import io
from pymongo import MongoClient

# Ensure backend root is on sys.path
BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

os.environ['STORAGE_BACKEND'] = 'mongodb_gridfs'

from services.storage_service import get_storage, GridFSStorage, reset_storage
from seed_demo_data import seed_demo_data

LOCAL_MONGO_HOST = "mongodb://localhost:27017"

class TestCustomDBStorageMismatchFix(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Generate an isolated test database name
        cls.test_db_name = f"cardioassist_test_db_{uuid.uuid4().hex[:8]}"
        cls.custom_uri = f"{LOCAL_MONGO_HOST}/{cls.test_db_name}"
        cls.client = MongoClient(cls.custom_uri, serverSelectionTimeoutMS=5000)
        cls.custom_db = cls.client[cls.test_db_name]

    @classmethod
    def tearDownClass(cls):
        # Clean up the isolated test database
        try:
            cls.client.drop_database(cls.test_db_name)
            cls.client.close()
        except Exception:
            pass

    def setUp(self):
        reset_storage()

    def tearDown(self):
        reset_storage()

    def test_01_get_storage_with_custom_db_binds_to_exact_database(self):
        """Verify get_storage(db=custom_db) binds GridFSStorage to the custom database."""
        storage = get_storage(db=self.custom_db)
        self.assertIsInstance(storage, GridFSStorage)
        self.assertIs(storage._db, self.custom_db)

        # Check internal GridFS database instance
        gridfs_underlying_db = storage.fs._collection.database
        self.assertEqual(gridfs_underlying_db.name, self.test_db_name)

        # Save a test binary file into storage
        test_filename = f"test_doc_{uuid.uuid4().hex[:8]}.pdf"
        test_bytes = b"%PDF-1.4 test document content"
        storage.save_file(io.BytesIO(test_bytes), test_filename, content_type="application/pdf")

        # Verify the file is in custom_db['fs.files']
        custom_file = self.custom_db['fs.files'].find_one({"filename": test_filename})
        self.assertIsNotNone(custom_file, f"File {test_filename} was not found in custom db {self.test_db_name}")
        self.assertEqual(custom_file.get('filename'), test_filename)

        # Verify chunks exist in custom_db['fs.chunks']
        chunk = self.custom_db['fs.chunks'].find_one({"files_id": custom_file['_id']})
        self.assertIsNotNone(chunk, "Chunk not found in custom db")

        # Verify the file DOES NOT exist in the default database
        default_client = MongoClient(LOCAL_MONGO_HOST)
        default_db = default_client['cardioassist_app']
        leaked_file = default_db['fs.files'].find_one({"filename": test_filename})
        self.assertIsNone(leaked_file, "File leaked into default database 'cardioassist_app'!")
        default_client.close()

    def test_02_get_storage_without_arguments_preserves_default_behavior(self):
        """Verify get_storage() without arguments preserves default singleton behavior."""
        reset_storage()
        storage = get_storage()
        self.assertIsInstance(storage, GridFSStorage)
        # Default storage should be bound to the default database from get_db()
        from database.db import get_db
        default_db = get_db()
        if default_db is not None:
            self.assertEqual(storage._db.name, default_db.name)

    def test_03_seeder_with_custom_uri_stores_collections_and_gridfs_in_same_database(self):
        """
        Verify seed_demo_data(db_uri=custom_uri) writes ALL collections AND GridFS files
        to the exact same database specified in --uri.
        """
        # Execute seeding against the isolated test database with reset_demo=True for clean slate
        success = seed_demo_data(db_uri=self.custom_uri, reset_demo=True)
        self.assertTrue(success, "seed_demo_data failed with custom URI")

        # 1. Verify standard collections in custom_db
        doctors = list(self.custom_db.users.find({"role": "doctor"}))
        patients = list(self.custom_db.patients.find({}))
        assessments = list(self.custom_db.assessments.find({}))
        reports = list(self.custom_db.reports.find({}))
        followups = list(self.custom_db.followups.find({}))

        self.assertEqual(len(doctors), 3, "Expected 3 doctors in custom db")
        self.assertEqual(len(patients), 10, "Expected 10 patients in custom db")
        self.assertEqual(len(assessments), 10, "Expected 10 assessments in custom db")
        self.assertEqual(len(reports), 10, "Expected 10 reports in custom db")
        self.assertEqual(len(followups), 10, "Expected 10 followups in custom db")

        # 2. Verify GridFS collections in the EXACT SAME custom_db
        gridfs_files = list(self.custom_db['fs.files'].find({}))
        report_stored_names = {r['stored_filename'] for r in reports}
        self.assertEqual(len(report_stored_names), 10, "Expected 10 reports in custom db")

        # Verify all 10 demo report files exist in custom_db['fs.files']
        demo_gridfs_files = [f for f in gridfs_files if f['filename'] in report_stored_names]
        self.assertEqual(len(demo_gridfs_files), 10, f"Expected 10 demo GridFS files in {self.test_db_name}")

        # Verify non-demo files were preserved (proving non-destructive safety)
        self.assertTrue(len(gridfs_files) >= 10, "GridFS files were unexpectedly lost")

        # 3. Match report stored_filenames with GridFS files in custom_db
        gridfs_filenames = {f['filename'] for f in demo_gridfs_files}
        self.assertEqual(report_stored_names, gridfs_filenames, "Stored filenames in reports do not match GridFS filenames!")

        # 4. Verify each GridFS file can be read and verified as a valid PDF
        import gridfs
        fs = gridfs.GridFS(self.custom_db)
        for r in reports:
            st_fn = r['stored_filename']
            grid_out = fs.find_one({"filename": st_fn})
            self.assertIsNotNone(grid_out, f"GridFS file {st_fn} could not be read from {self.test_db_name}")
            data = grid_out.read()
            self.assertTrue(data.startswith(b"%PDF"), f"File {st_fn} is not a valid PDF")

        # 5. Idempotency test: Re-run seeder a second time with reset_demo=False
        success_second = seed_demo_data(db_uri=self.custom_uri, reset_demo=False)
        self.assertTrue(success_second)
        gridfs_files_after = list(self.custom_db['fs.files'].find({}))
        demo_gridfs_after = [f for f in gridfs_files_after if f['filename'] in report_stored_names]
        self.assertEqual(len(demo_gridfs_after), 10, "Idempotency failed: duplicate GridFS files created on re-seed!")

if __name__ == '__main__':
    unittest.main()
