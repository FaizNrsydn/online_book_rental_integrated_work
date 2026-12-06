"""Token authentication and role-based access control helpers for BOOKRENT."""
from functools import wraps
import os
import secrets

from flask import current_app, g, request
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from data import REVOKED_TOKENS, STORE, STORE_LOCK
from utils import failure

_EPHEMERAL_DEV_SECRET = secrets.token_hex(32)
TOKEN_SALT = "bookrent-auth-token"
DEFAULT_TOKEN_MAX_AGE = 60 * 60 * 24 * 7  # 7 days


def resolve_secret_key():
    """Return SECRET_KEY from environment, or an ephemeral random key for local dev."""
    env_key = os.environ.get("SECRET_KEY", "").strip()
    if env_key:
        return env_key
    if os.environ.get("APP_ENV", "development").lower() == "production":
        raise RuntimeError("SECRET_KEY wajib diatur pada environment production.")
    return _EPHEMERAL_DEV_SECRET


def _serializer():
    secret = current_app.config.get("SECRET_KEY") or resolve_secret_key()
    return URLSafeTimedSerializer(secret, salt=TOKEN_SALT)


def generate_auth_token(user):
    """Create a signed token containing user_id, role, and unique jti."""
    payload = {
        "user_id": user["user_id"],
        "role": user["role"],
        "jti": secrets.token_hex(12),
    }
    return _serializer().dumps(payload)


def extract_bearer_token():
    """Read token from Authorization: Bearer <token> or X-Auth-Token header."""
    auth_header = request.headers.get("Authorization", "").strip()
    if auth_header.lower().startswith("bearer "):
        return auth_header[7:].strip()
    alt_header = request.headers.get("X-Auth-Token", "").strip()
    return alt_header or None


def authenticate_request():
    """Validate bearer token and return (user_dict, jti, error_tuple)."""
    token = extract_bearer_token()
    if not token:
        return None, None, ("Autentikasi diperlukan. Silakan login terlebih dahulu.", 401)

    max_age = int(current_app.config.get("TOKEN_MAX_AGE", DEFAULT_TOKEN_MAX_AGE))
    try:
        payload = _serializer().loads(token, max_age=max_age)
    except SignatureExpired:
        return None, None, ("Sesi login telah berakhir. Silakan login kembali.", 401)
    except BadSignature:
        return None, None, ("Token autentikasi tidak valid.", 401)

    jti = payload.get("jti")
    user_id = payload.get("user_id")
    if not jti or not user_id:
        return None, None, ("Token autentikasi tidak lengkap.", 401)

    with STORE_LOCK:
        if jti in REVOKED_TOKENS:
            return None, None, ("Sesi telah logout. Silakan login kembali.", 401)
        user = STORE["users"].get(user_id)
        if not user:
            return None, None, ("Akun pengguna tidak ditemukan.", 401)
        if user.get("account_status") != "active":
            return None, None, ("Akun tidak aktif. Hubungi administrator.", 403)
        return dict(user), jti, None


def get_optional_user():
    """Return authenticated user dict if a valid bearer token is present, else None."""
    if hasattr(g, "current_user") and g.current_user is not None:
        return g.current_user
    token = extract_bearer_token()
    if not token:
        return None
    user, jti, err = authenticate_request()
    if err or not user:
        return None
    g.current_user = user
    g.token_jti = jti
    return user


def require_auth(fn):
    """Require a valid active authenticated user on the Flask route."""
    @wraps(fn)
    def wrapper(*args, **kwargs):
        user, jti, err = authenticate_request()
        if err:
            return failure(*err)
        g.current_user = user
        g.token_jti = jti
        return fn(*args, **kwargs)
    return wrapper


def require_role(*roles):
    """Require authentication and membership in one of the allowed roles."""
    def decorator(fn):
        @wraps(fn)
        @require_auth
        def wrapper(*args, **kwargs):
            if g.current_user.get("role") not in roles:
                return failure("Akses ditolak. Anda tidak memiliki izin untuk fitur ini.", 403)
            return fn(*args, **kwargs)
        return wrapper
    return decorator
