"""Register, login, logout, and current-user endpoints for BOOKRENT."""
from flask import Blueprint, g, request

from security import authenticate_request, generate_auth_token, require_auth
import storage
from storage import StorageError
from utils import failure, get_json_body, success

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")


def _public_user(user):
    """Return only the User entity fields; never expose password hashes."""
    return dict(user)


@auth_bp.post("/register")
def register():
    body = get_json_body(request)
    if body is None:
        return failure("Body harus berupa objek JSON.", 400)

    allowed = {"full_name", "email", "phone_number", "address", "password", "confirm_password"}
    unknown = sorted(set(body) - allowed)
    if unknown:
        return failure("Terdapat atribut yang tidak dikenal.", 400, {"unknown_fields": unknown})

    full_name = body.get("full_name")
    email = body.get("email")
    phone_number = body.get("phone_number")
    address = body.get("address")
    password = body.get("password")
    confirm_password = body.get("confirm_password")

    if not isinstance(full_name, str) or not full_name.strip():
        return failure("Nama lengkap wajib diisi.", 400)
    if not isinstance(email, str) or "@" not in email or email.startswith("@") or email.endswith("@"):
        return failure("Email tidak valid.", 400)
    if not isinstance(phone_number, str) or not phone_number.strip():
        return failure("Nomor telepon wajib diisi.", 400)
    if not isinstance(address, str) or not address.strip():
        return failure("Alamat wajib diisi.", 400)
    if not isinstance(password, str) or len(password) < 8:
        return failure("Password minimal harus terdiri dari 8 karakter.", 400)
    if "confirm_password" in body and password != confirm_password:
        return failure("Password dan konfirmasi password tidak sama.", 400)

    try:
        user = storage.create_user(
            {
                "full_name": full_name.strip(),
                "email": email.strip().lower(),
                "phone_number": phone_number.strip(),
                "address": address.strip(),
                "role": "member",
                "account_status": "active",
            },
            password,
        )
    except StorageError as exc:
        return failure(exc.message, exc.status_code, exc.details)

    token = generate_auth_token(user)
    return success(
        _public_user(user),
        "Registrasi berhasil. Akun dibuat sebagai Member.",
        201,
        token=token,
    )


@auth_bp.post("/login")
def login():
    body = get_json_body(request)
    if body is None:
        return failure("Body harus berupa objek JSON.", 400)

    email = body.get("email")
    password = body.get("password")
    if not isinstance(email, str) or not isinstance(password, str) or not email.strip() or not password:
        return failure("Email dan password wajib diisi.", 400)

    try:
        user = storage.verify_user_credentials(email, password)
    except StorageError as exc:
        return failure(exc.message, exc.status_code, exc.details)

    token = generate_auth_token(user)
    return success(_public_user(user), "Login berhasil.", token=token)


@auth_bp.post("/logout")
def logout():
    _, jti, err = authenticate_request()
    if not err and jti:
        storage.revoke_token(jti)
    return success(None, "Logout berhasil.")


@auth_bp.get("/me")
@require_auth
def me():
    return success(_public_user(g.current_user), "Profil pengguna berhasil diambil.")
