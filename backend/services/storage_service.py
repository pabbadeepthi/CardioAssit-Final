import os
import io
import mimetypes
from flask import send_from_directory, send_file, Response

class BaseStorage:
    """Base class for CardioAssist report document storage."""
    def save_file(self, file_source, stored_filename, content_type=None):
        """
        Saves a file to storage.
        file_source can be a file path (str) or a file-like object (bytes / BytesIO / FileStorage).
        Returns stored_filename.
        """
        raise NotImplementedError

    def serve_file(self, stored_filename, download_name=None):
        """
        Serves the file as a Flask response (with proper Content-Type).
        """
        raise NotImplementedError

    def delete_file(self, stored_filename):
        """Deletes the file from storage. Returns True if deleted or did not exist."""
        raise NotImplementedError

    def file_exists(self, stored_filename):
        """Checks if a file exists in storage."""
        raise NotImplementedError


class DiskStorage(BaseStorage):
    """Local disk storage implementation (used in local development and Render with persistent disk)."""
    def __init__(self, upload_folder=None):
        if upload_folder is None:
            upload_folder = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'uploads')
        self.upload_folder = upload_folder
        os.makedirs(self.upload_folder, exist_ok=True)

    def save_file(self, file_source, stored_filename, content_type=None):
        dest_path = os.path.join(self.upload_folder, stored_filename)
        if isinstance(file_source, str):
            if os.path.abspath(file_source) != os.path.abspath(dest_path):
                import shutil
                shutil.copy2(file_source, dest_path)
        elif hasattr(file_source, 'read'):
            file_source.seek(0)
            with open(dest_path, 'wb') as f:
                f.write(file_source.read())
        elif isinstance(file_source, bytes):
            with open(dest_path, 'wb') as f:
                f.write(file_source)
        return stored_filename

    def serve_file(self, stored_filename, download_name=None):
        file_path = os.path.join(self.upload_folder, stored_filename)
        if not os.path.exists(file_path):
            return None
        return send_from_directory(self.upload_folder, stored_filename, download_name=download_name)

    def delete_file(self, stored_filename):
        file_path = os.path.join(self.upload_folder, stored_filename)
        if os.path.exists(file_path):
            try:
                os.remove(file_path)
                return True
            except Exception as e:
                print(f"Warning: Failed to delete disk file {file_path}: {e}")
                return False
        return True

    def file_exists(self, stored_filename):
        file_path = os.path.join(self.upload_folder, stored_filename)
        return os.path.exists(file_path)


class R2Storage(BaseStorage):
    """
    Cloudflare R2 (S3-compatible) storage implementation.
    Allows persistent medical document storage across container restarts on free hosting (Render Free).
    Keeps buckets private; documents are served exclusively via authenticated API streaming.
    """
    def __init__(self, account_id, access_key_id, secret_access_key, bucket_name):
        import boto3
        from botocore.config import Config

        self.bucket_name = bucket_name
        endpoint_url = f"https://{account_id}.r2.cloudflarestorage.com"
        
        self.client = boto3.client(
            's3',
            endpoint_url=endpoint_url,
            aws_access_key_id=access_key_id,
            aws_secret_access_key=secret_access_key,
            config=Config(signature_version='s3v4'),
            region_name='auto'
        )

    def save_file(self, file_source, stored_filename, content_type=None):
        if not content_type:
            content_type, _ = mimetypes.guess_type(stored_filename)
            content_type = content_type or 'application/octet-stream'

        extra_args = {'ContentType': content_type}

        try:
            if isinstance(file_source, str):
                with open(file_source, 'rb') as f:
                    self.client.upload_fileobj(f, self.bucket_name, stored_filename, ExtraArgs=extra_args)
            elif hasattr(file_source, 'read'):
                file_source.seek(0)
                self.client.upload_fileobj(file_source, self.bucket_name, stored_filename, ExtraArgs=extra_args)
            elif isinstance(file_source, bytes):
                buf = io.BytesIO(file_source)
                self.client.upload_fileobj(buf, self.bucket_name, stored_filename, ExtraArgs=extra_args)
            return stored_filename
        except Exception as e:
            print(f"R2Storage upload error for {stored_filename}: {e}")
            raise

    def serve_file(self, stored_filename, download_name=None):
        try:
            response = self.client.get_object(Bucket=self.bucket_name, Key=stored_filename)
            content_type = response.get('ContentType', 'application/pdf')
            body_bytes = response['Body'].read()
            
            buf = io.BytesIO(body_bytes)
            return send_file(
                buf,
                mimetype=content_type,
                as_attachment=False,
                download_name=download_name or stored_filename
            )
        except Exception as e:
            error_code = getattr(e, 'response', {}).get('Error', {}).get('Code', '')
            if error_code in ('404', 'NoSuchKey') or 'NoSuchKey' in str(e):
                return None
            print(f"R2 storage error retrieving {stored_filename}: {e}")
            return None

    def delete_file(self, stored_filename):
        try:
            self.client.delete_object(Bucket=self.bucket_name, Key=stored_filename)
            return True
        except Exception as e:
            print(f"Warning: R2 failed to delete {stored_filename}: {e}")
            return False

    def file_exists(self, stored_filename):
        try:
            self.client.head_object(Bucket=self.bucket_name, Key=stored_filename)
            return True
        except Exception:
            return False


_storage_instance = None

def get_storage():
    """
    Factory function returning the configured storage backend:
    - R2Storage if Cloudflare R2 credentials (R2_ACCOUNT_ID, R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY, R2_BUCKET_NAME) are set.
    - DiskStorage fallback for local development or when explicit persistent disk is configured.
    - In production (Render or FLASK_ENV=production), persistent storage is strictly required.
      Silent fallback to ephemeral DiskStorage is blocked.
    """
    global _storage_instance
    if _storage_instance is not None:
        return _storage_instance

    is_production = os.getenv('FLASK_ENV', 'development').lower() == 'production' or bool(os.getenv('RENDER'))

    r2_account_id = os.getenv('R2_ACCOUNT_ID')
    r2_access_key = os.getenv('R2_ACCESS_KEY_ID')
    r2_secret_key = os.getenv('R2_SECRET_ACCESS_KEY')
    r2_bucket = os.getenv('R2_BUCKET_NAME')

    if r2_account_id and r2_access_key and r2_secret_key and r2_bucket:
        try:
            _storage_instance = R2Storage(
                account_id=r2_account_id,
                access_key_id=r2_access_key,
                secret_access_key=r2_secret_key,
                bucket_name=r2_bucket
            )
            print("Storage initialized: Cloudflare R2 (S3-compatible)")
            return _storage_instance
        except Exception as e:
            if is_production:
                raise RuntimeError(
                    f"CRITICAL STORAGE CONFIGURATION ERROR: Failed to initialize Cloudflare R2 storage in production: {e}. "
                    "Ensure R2_ACCOUNT_ID, R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY, and R2_BUCKET_NAME are valid."
                )
            print(f"Warning: Failed to initialize Cloudflare R2 storage: {e}. Falling back to DiskStorage.")

    # Check if persistent disk is explicitly mounted (e.g. Render Starter persistent disk)
    disk_mount = os.getenv('PERSISTENT_DISK_PATH')
    allow_disk_in_prod = os.getenv('ALLOW_DISK_STORAGE_IN_PRODUCTION', 'false').lower() in ('true', '1')

    if is_production and not disk_mount and not allow_disk_in_prod:
        raise RuntimeError(
            "CRITICAL STORAGE CONFIGURATION ERROR: Persistent storage is required in production on Render. "
            "Render Free container filesystems are ephemeral and reset on restart, causing uploaded patient documents to be lost. "
            "Please configure Cloudflare R2 (R2_ACCOUNT_ID, R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY, R2_BUCKET_NAME), "
            "or set PERSISTENT_DISK_PATH=/path/to/mount (or ALLOW_DISK_STORAGE_IN_PRODUCTION=true) if using a paid persistent Render disk."
        )

    _storage_instance = DiskStorage(upload_folder=disk_mount)
    return _storage_instance
