"""Rental and return endpoints with role-based access control."""
from datetime import date, timedelta
from flask import Blueprint, g, request

from data import STORE, STORE_LOCK
from security import require_auth, require_role
from utils import (
    allowed_fields, failure, get_json_body, next_id, parse_iso_date, rental_view, success
)

rentals_bp = Blueprint("rentals", __name__, url_prefix="/api/rentals")
RENTAL_UPDATE_FIELDS = {"user_id", "book_id", "rental_date", "due_date"}


def _validate_rental_references(user_id, book_id):
    user = STORE["users"].get(user_id)
    if not user:
        return None, None, ("Pengguna tidak ditemukan.", 404)
    if user["account_status"] != "active":
        return None, None, ("Hanya pengguna dengan account_status active yang dapat menyewa buku.", 409)
    book = STORE["books"].get(book_id)
    if not book:
        return None, None, ("Buku tidak ditemukan.", 404)
    if not book["is_active"]:
        return None, None, ("Buku sedang tidak aktif dan tidak dapat disewa.", 409)
    return user, book, None


@rentals_bp.get("")
@require_auth
def list_rentals():
    requested_user_id = request.args.get("user_id")
    status = request.args.get("status")
    keyword = request.args.get("search", "").strip().lower()

    if g.current_user["role"] == "member":
        if requested_user_id and requested_user_id != g.current_user["user_id"]:
            return failure("Akses ditolak. Member tidak boleh mengakses transaksi member lain.", 403)
        effective_user_id = g.current_user["user_id"]
    else:
        effective_user_id = requested_user_id

    with STORE_LOCK:
        rentals = [rental_view(r, STORE) for r in STORE["rentals"].values()]

    if effective_user_id:
        rentals = [r for r in rentals if r["user_id"] == effective_user_id]
    if status:
        rentals = [r for r in rentals if r["status"] == status]
    if keyword:
        rentals = [
            r for r in rentals
            if keyword in r["rental_id"].lower()
            or keyword in str(r.get("user_name") or "").lower()
            or keyword in str(r.get("book_title") or "").lower()
        ]
    return success(rentals, "Daftar transaksi berhasil diambil.")


@rentals_bp.post("")
@require_auth
def create_rental():
    body = get_json_body(request)
    if body is None:
        return failure("Body harus berupa objek JSON.", 400)
    allowed = {"user_id", "book_id", "rental_date", "due_date"}
    unknown = allowed_fields(body, allowed)
    if unknown:
        return failure("Terdapat atribut yang tidak dikenal.", 400, {"unknown_fields": unknown})

    user_id = body.get("user_id")
    book_id = body.get("book_id")
    if g.current_user["role"] == "member":
        if user_id is None:
            user_id = g.current_user["user_id"]
        elif user_id != g.current_user["user_id"]:
            return failure("Member hanya dapat membuat penyewaan untuk akunnya sendiri.", 403)

    if not isinstance(user_id, str) or not user_id.strip() or not isinstance(book_id, str) or not book_id.strip():
        return failure("user_id dan book_id wajib diisi dalam bentuk string.", 400)

    try:
        rental_date = parse_iso_date(body.get("rental_date", date.today().isoformat()), "rental_date")
        due_date = parse_iso_date(body.get("due_date", (rental_date + timedelta(days=7)).isoformat()), "due_date")
    except ValueError as exc:
        return failure(str(exc), 400)
    if due_date < rental_date:
        return failure("due_date tidak boleh lebih awal daripada rental_date.", 400)

    with STORE_LOCK:
        _, book, reference_error = _validate_rental_references(user_id, book_id)
        if reference_error:
            return failure(*reference_error)
        if book["available_copies"] <= 0:
            return failure("Stok buku tidak tersedia untuk disewa.", 409)
        rental_id = next_id("R", STORE["rentals"])
        rental = {
            "rental_id": rental_id,
            "user_id": user_id,
            "book_id": book_id,
            "rental_date": rental_date.isoformat(),
            "due_date": due_date.isoformat(),
            "return_date": None,
            "status": "borrowed",
        }
        STORE["rentals"][rental_id] = rental
        book["available_copies"] -= 1
        result = rental_view(rental, STORE)
    return success(result, "Penyewaan buku berhasil dibuat dan stok telah diperbarui.", 201)


@rentals_bp.get("/<rental_id>")
@require_auth
def get_rental(rental_id):
    with STORE_LOCK:
        rental = STORE["rentals"].get(rental_id)
        if not rental:
            return failure("Transaksi penyewaan tidak ditemukan.", 404)
        if g.current_user["role"] == "member" and rental["user_id"] != g.current_user["user_id"]:
            return failure("Akses ditolak. Member tidak boleh mengakses transaksi member lain.", 403)
        return success(rental_view(rental, STORE), "Detail transaksi berhasil diambil.")


@rentals_bp.put("/<rental_id>")
@require_role("admin")
def update_rental(rental_id):
    body = get_json_body(request)
    if body is None:
        return failure("Body harus berupa objek JSON.", 400)
    unknown = allowed_fields(body, RENTAL_UPDATE_FIELDS)
    if unknown:
        return failure("Terdapat atribut yang tidak dikenal.", 400, {"unknown_fields": unknown})
    if not body:
        return failure("Minimal satu atribut harus dikirim untuk diperbarui.", 400)

    with STORE_LOCK:
        rental = STORE["rentals"].get(rental_id)
        if not rental:
            return failure("Transaksi penyewaan tidak ditemukan.", 404)
        if rental["return_date"] is not None:
            return failure("Transaksi yang sudah dikembalikan tidak dapat diperbarui.", 409)

        new_user_id = body.get("user_id", rental["user_id"])
        new_book_id = body.get("book_id", rental["book_id"])
        if not isinstance(new_user_id, str) or not new_user_id.strip() or not isinstance(new_book_id, str) or not new_book_id.strip():
            return failure("user_id dan book_id harus berupa string yang tidak kosong.", 400)
        _, new_book, reference_error = _validate_rental_references(new_user_id, new_book_id)
        if reference_error:
            return failure(*reference_error)

        try:
            new_rental_date = parse_iso_date(body.get("rental_date", rental["rental_date"]), "rental_date")
            new_due_date = parse_iso_date(body.get("due_date", rental["due_date"]), "due_date")
        except ValueError as exc:
            return failure(str(exc), 400)
        if new_due_date < new_rental_date:
            return failure("due_date tidak boleh lebih awal daripada rental_date.", 400)

        old_book_id = rental["book_id"]
        if new_book_id != old_book_id:
            if new_book["available_copies"] <= 0:
                return failure("Stok buku pengganti tidak tersedia.", 409)
            old_book = STORE["books"].get(old_book_id)
            if old_book:
                if old_book["available_copies"] >= old_book["total_copies"]:
                    return failure("Stok buku lama tidak konsisten.", 409)
                old_book["available_copies"] += 1
            new_book["available_copies"] -= 1

        rental["user_id"] = new_user_id
        rental["book_id"] = new_book_id
        rental["rental_date"] = new_rental_date.isoformat()
        rental["due_date"] = new_due_date.isoformat()
        result = rental_view(rental, STORE)
    return success(result, "Transaksi penyewaan berhasil diperbarui.")


@rentals_bp.patch("/<rental_id>/return")
@require_auth
def return_rental(rental_id):
    body = get_json_body(request)
    if body is None:
        body = {}
    unknown = allowed_fields(body, {"return_date"})
    if unknown:
        return failure("Terdapat atribut yang tidak dikenal.", 400, {"unknown_fields": unknown})
    try:
        return_date = parse_iso_date(body.get("return_date", date.today().isoformat()), "return_date")
    except ValueError as exc:
        return failure(str(exc), 400)

    with STORE_LOCK:
        rental = STORE["rentals"].get(rental_id)
        if not rental:
            return failure("Transaksi penyewaan tidak ditemukan.", 404)
        if g.current_user["role"] == "member" and rental["user_id"] != g.current_user["user_id"]:
            return failure("Akses ditolak. Member hanya dapat mengembalikan buku miliknya sendiri.", 403)
        if rental["return_date"] is not None:
            return failure("Buku pada transaksi ini sudah dikembalikan.", 409)
        rental_date = parse_iso_date(rental["rental_date"], "rental_date")
        if return_date < rental_date:
            return failure("return_date tidak boleh lebih awal daripada rental_date.", 400)
        book = STORE["books"].get(rental["book_id"])
        if not book:
            return failure("Data buku terkait transaksi tidak ditemukan.", 409)
        if book["available_copies"] >= book["total_copies"]:
            return failure("Stok tidak dapat ditambah karena sudah mencapai total_copies.", 409)
        rental["return_date"] = return_date.isoformat()
        rental["status"] = "returned"
        book["available_copies"] += 1
        result = rental_view(rental, STORE)
    return success(result, "Pengembalian berhasil diproses dan stok buku telah diperbarui.")


@rentals_bp.delete("/<rental_id>")
@require_role("admin")
def delete_rental(rental_id):
    with STORE_LOCK:
        rental = STORE["rentals"].get(rental_id)
        if not rental:
            return failure("Transaksi penyewaan tidak ditemukan.", 404)
        if rental["return_date"] is None:
            book = STORE["books"].get(rental["book_id"])
            if book and book["available_copies"] < book["total_copies"]:
                book["available_copies"] += 1
        deleted = STORE["rentals"].pop(rental_id)
        result = rental_view(deleted, STORE)
    return success(result, "Transaksi berhasil dihapus. Jika transaksi masih aktif, stok buku telah dikembalikan.")
