"""User CRUD endpoints (Admin-protected except own-profile read)."""
from flask import Blueprint, g, request
from werkzeug.security import generate_password_hash

from data import CREDENTIALS, STORE, STORE_LOCK
from security import require_auth, require_role
from utils import allowed_fields, failure, get_json_body, next_id, success

users_bp = Blueprint("users", __name__, url_prefix="/api/users")
USER_FIELDS = {"full_name", "email", "phone_number", "address", "role", "account_status"}


def _email_exists(email, exclude_id=None):
    normalized = email.strip().lower()
    return any(
        user_id != exclude_id and user["email"].strip().lower() == normalized
        for user_id, user in STORE["users"].items()
    )


@users_bp.get("")
@require_role("admin")
def list_users():
    role = request.args.get("role")
    status = request.args.get("status")
    keyword = request.args.get("search", "").strip().lower()
    with STORE_LOCK:
        users = [dict(u) for u in STORE["users"].values()]
    if role:
        users = [u for u in users if u["role"] == role]
    if status:
        users = [u for u in users if u["account_status"] == status]
    if keyword:
        users = [
            u for u in users
            if keyword in u["full_name"].lower()
            or keyword in u["email"].lower()
            or keyword in u["phone_number"].lower()
            or keyword in u["user_id"].lower()
        ]
    return success(users, "Daftar pengguna berhasil diambil.")


@users_bp.post("")
@require_role("admin")
def create_user():
    body = get_json_body(request)
    if body is None:
        return failure("Body harus berupa objek JSON.", 400)
    unknown = allowed_fields(body, USER_FIELDS | {"password"})
    if unknown:
        return failure("Terdapat atribut yang tidak dikenal.", 400, {"unknown_fields": unknown})

    full_name = body.get("full_name")
    email = body.get("email")
    if not isinstance(full_name, str) or not full_name.strip():
        return failure("full_name wajib diisi.", 400)
    if not isinstance(email, str) or "@" not in email or email.startswith("@") or email.endswith("@"):
        return failure("email wajib diisi dengan format yang valid.", 400)

    role = body.get("role", "member")
    account_status = body.get("account_status", "active")
    if role not in ("admin", "member"):
        return failure("role hanya boleh bernilai admin atau member.", 400)
    if account_status not in ("active", "inactive"):
        return failure("account_status hanya boleh bernilai active atau inactive.", 400)

    raw_password = body.get("password")
    if raw_password is not None:
        if not isinstance(raw_password, str) or len(raw_password) < 8:
            return failure("Password minimal harus terdiri dari 8 karakter.", 400)
        password_to_hash = raw_password
    else:
        password_to_hash = "Member123!"

    with STORE_LOCK:
        if _email_exists(email):
            return failure("Email sudah terdaftar.", 409)
        user_id = next_id("U", STORE["users"])
        user = {
            "user_id": user_id,
            "full_name": full_name.strip(),
            "email": email.strip().lower(),
            "phone_number": str(body.get("phone_number", "")).strip(),
            "address": str(body.get("address", "")).strip(),
            "role": role,
            "account_status": account_status,
        }
        STORE["users"][user_id] = user
        CREDENTIALS[user_id] = generate_password_hash(password_to_hash)
    return success(dict(user), "Pengguna berhasil ditambahkan.", 201)


@users_bp.get("/<user_id>")
@require_auth
def get_user(user_id):
    if g.current_user["role"] != "admin" and g.current_user["user_id"] != user_id:
        return failure("Akses ditolak. Anda tidak dapat mengakses data pengguna lain.", 403)
    with STORE_LOCK:
        user = STORE["users"].get(user_id)
        if not user:
            return failure("Pengguna tidak ditemukan.", 404)
        return success(dict(user), "Detail pengguna berhasil diambil.")


@users_bp.put("/<user_id>")
@require_role("admin")
def update_user(user_id):
    body = get_json_body(request)
    if body is None:
        return failure("Body harus berupa objek JSON.", 400)
    unknown = allowed_fields(body, USER_FIELDS | {"password"})
    if unknown:
        return failure("Terdapat atribut yang tidak dikenal.", 400, {"unknown_fields": unknown})
    if not body:
        return failure("Minimal satu atribut harus dikirim untuk diperbarui.", 400)

    with STORE_LOCK:
        user = STORE["users"].get(user_id)
        if not user:
            return failure("Pengguna tidak ditemukan.", 404)
        if "full_name" in body and (not isinstance(body["full_name"], str) or not body["full_name"].strip()):
            return failure("full_name tidak boleh kosong.", 400)
        if "email" in body:
            email = body["email"]
            if not isinstance(email, str) or "@" not in email or email.startswith("@") or email.endswith("@"):
                return failure("email tidak valid.", 400)
            if _email_exists(email, exclude_id=user_id):
                return failure("Email sudah digunakan pengguna lain.", 409)
        if "role" in body and body["role"] not in ("admin", "member"):
            return failure("role hanya boleh bernilai admin atau member.", 400)
        if "account_status" in body and body["account_status"] not in ("active", "inactive"):
            return failure("account_status hanya boleh bernilai active atau inactive.", 400)
        if "password" in body:
            if not isinstance(body["password"], str) or len(body["password"]) < 8:
                return failure("Password minimal harus terdiri dari 8 karakter.", 400)

        for field, value in body.items():
            if field == "password":
                CREDENTIALS[user_id] = generate_password_hash(value)
            elif field == "email":
                user[field] = value.strip().lower()
            elif field in ("full_name", "phone_number", "address"):
                user[field] = value.strip() if isinstance(value, str) else value
            else:
                user[field] = value
        updated = dict(user)
    return success(updated, "Data pengguna berhasil diperbarui.")


@users_bp.delete("/<user_id>")
@require_role("admin")
def delete_user(user_id):
    if g.current_user["user_id"] == user_id:
        return failure("Admin yang sedang login tidak dapat menghapus atau menonaktifkan akunnya sendiri.", 409)

    with STORE_LOCK:
        user = STORE["users"].get(user_id)
        if not user:
            return failure("Pengguna tidak ditemukan.", 404)
        has_history = any(r["user_id"] == user_id for r in STORE["rentals"].values())
        if has_history:
            user["account_status"] = "inactive"
            return success(dict(user), "Pengguna memiliki riwayat transaksi sehingga akun dinonaktifkan, bukan dihapus.")
        deleted = STORE["users"].pop(user_id)
        CREDENTIALS.pop(user_id, None)
    return success(deleted, "Pengguna berhasil dihapus.")
