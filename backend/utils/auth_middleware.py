import os
import datetime
import uuid
from functools import wraps
import jwt
from flask import request, jsonify

JWT_SECRET_DEV_DEFAULT = 'cardioassist-development-secret-key-change-in-production'
JWT_ALGORITHM = 'HS256'
JWT_EXPIRATION_HOURS = int(os.getenv('JWT_EXPIRATION_HOURS', '24'))

# In-memory revocation set as fast-path and fallback cache
_REVOKED_TOKENS_CACHE = set()

def get_jwt_secret():
    secret = os.getenv('JWT_SECRET')
    is_prod = os.getenv('FLASK_ENV', 'development').lower() == 'production' or bool(os.getenv('RENDER'))
    if is_prod:
        if not secret or secret == JWT_SECRET_DEV_DEFAULT:
            raise RuntimeError(
                "CRITICAL SECURITY CONFIGURATION ERROR: A strong, unique JWT_SECRET environment "
                "variable is required in production mode. Refusing to run with default secret."
            )
        return secret
    return secret or JWT_SECRET_DEV_DEFAULT

def generate_jwt(user_id, role, email=None, expires_in_hours=None):
    """Generates a signed JWT with standard claims and a unique JTI."""
    if expires_in_hours is None:
        expires_in_hours = JWT_EXPIRATION_HOURS
        
    now = datetime.datetime.now(datetime.timezone.utc)
    token_jti = str(uuid.uuid4())
    payload = {
        'jti': token_jti,
        'sub': str(user_id),
        'role': str(role).lower(),
        'email': str(email or ''),
        'iat': now,
        'exp': now + datetime.timedelta(hours=expires_in_hours)
    }
    return jwt.encode(payload, get_jwt_secret(), algorithm=JWT_ALGORITHM)

def revoke_token(jti=None, exp=None, token_str=None):
    """
    Revokes a token server-side by adding its JTI and/or token string to the revocation store.
    Stores in MongoDB revoked_tokens collection and local memory cache.
    """
    if jti:
        _REVOKED_TOKENS_CACHE.add(str(jti))
    if token_str:
        _REVOKED_TOKENS_CACHE.add(str(token_str))

    try:
        from database.db import get_revoked_tokens_collection
        revoked_col = get_revoked_tokens_collection()
        if revoked_col is not None:
            revoked_col.update_one(
                {"jti": str(jti) if jti else str(token_str)},
                {"$set": {
                    "jti": str(jti) if jti else None,
                    "token": str(token_str) if token_str else None,
                    "revoked_at": datetime.datetime.now(datetime.timezone.utc),
                    "exp": exp
                }},
                upsert=True
            )
            return True
    except Exception as e:
        print(f"Warning: Failed to persist token revocation to database: {e}")
    return True

def is_token_revoked(jti=None, token_str=None):
    """Checks whether a token has been explicitly revoked."""
    if jti and str(jti) in _REVOKED_TOKENS_CACHE:
        return True
    if token_str and str(token_str) in _REVOKED_TOKENS_CACHE:
        return True

    try:
        from database.db import get_revoked_tokens_collection
        revoked_col = get_revoked_tokens_collection()
        if revoked_col is not None:
            query = []
            if jti:
                query.append({"jti": str(jti)})
            if token_str:
                query.append({"token": str(token_str)})
            if query:
                found = revoked_col.find_one({"$or": query})
                if found:
                    if jti:
                        _REVOKED_TOKENS_CACHE.add(str(jti))
                    return True
    except Exception as e:
        print(f"Warning: Failed to check token revocation in database: {e}")
    return False

def decode_jwt(token, check_revocation=True):
    """
    Decodes and validates a JWT.
    Enforces signature, expiration, and server-side revocation denylist.
    Returns (payload, error_message).
    """
    if not token:
        return None, "Authentication token is missing."
        
    try:
        payload = jwt.decode(token, get_jwt_secret(), algorithms=[JWT_ALGORITHM])
        
        # Verify server-side revocation status
        if check_revocation:
            if is_token_revoked(jti=payload.get('jti'), token_str=token):
                return None, "Authentication token has been revoked. Please log in again."
                
        return payload, None
    except jwt.ExpiredSignatureError:
        return None, "Authentication token has expired. Please log in again."
    except jwt.InvalidTokenError as e:
        return None, f"Invalid authentication token: {str(e)}"
    except Exception as e:
        return None, "Failed to authenticate token."

def extract_token():
    """
    Extracts JWT token strictly from Authorization Bearer header.
    Query parameter token extraction is completely disabled for security.
    """
    auth_header = request.headers.get('Authorization')
    if auth_header:
        parts = auth_header.strip().split()
        if len(parts) == 2 and parts[0].lower() == 'bearer':
            return parts[1]
        elif len(parts) == 1 and not auth_header.lower().startswith('bearer'):
            return parts[0]
            
    return None

def token_required(f):
    """Decorator that validates JWT and passes current_user to the route."""
    @wraps(f)
    def decorated(*args, **kwargs):
        token = extract_token()
        if not token:
            return jsonify({
                "success": False,
                "message": "Authentication token is required."
            }), 401
            
        payload, err = decode_jwt(token)
        if err or not payload:
            return jsonify({
                "success": False,
                "message": err or "Invalid token."
            }), 401
            
        current_user = {
            'id': payload.get('sub'),
            'role': payload.get('role'),
            'email': payload.get('email', ''),
            'jti': payload.get('jti')
        }
        request.current_user = current_user
        return f(current_user, *args, **kwargs)
        
    return decorated

def role_required(*allowed_roles):
    """
    Decorator enforcing that current_user has one of the allowed roles.
    Must be used along with token_required.
    """
    allowed = [r.lower() for r in allowed_roles]
    def decorator(f):
        @wraps(f)
        def decorated(current_user, *args, **kwargs):
            user_role = str(current_user.get('role', '')).lower()
            if user_role not in allowed:
                return jsonify({
                    "success": False,
                    "message": f"Access forbidden: role '{user_role}' is not authorized for this resource."
                }), 403
            return f(current_user, *args, **kwargs)
        return decorated
    return decorator
