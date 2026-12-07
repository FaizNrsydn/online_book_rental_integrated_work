"""Rental and return endpoints with role-based access control."""
from datetime import date, timedelta
from flask import Blueprint, g, request

from security import require_auth, require_role
import storage
from storage import StorageError
from utils import (
    allowed_fields, failure, get_json_body, parse_iso_date, success
)

rentals_bp = Blueprint("rentals", __name__, url_prefix="/api/rentals")
RENTAL_UPDATE_FIELDS = {"user_id", "book_id", "rental_date", "due_date"}


@rentals_bp.get("")
@require_auth
def list_rentals():
    requested_user_id = request.args.get("user_id")
    status = request.args.get("status")
    keyword = request.args.get("search", "")

    if g.current_user["role"] == "member":
        if requested_user_id and requested_user_id != g.current_user["user_id"]:
            return failure("Akses ditolak. Member tidak boleh mengakses transaksi member lain.", 403)
        effective_user_id = g.current_user["user_id"]
    else:
        effective_user_id = requested_user_id

    rentals = storage.list_rentals(
        user_id=effective_user_id,
        status=status,
        search=keyword,
    )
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

    try:
        result = storage.create_rental(user_id.strip(), book_id.strip(), rental_date, due_date)
    except StorageError as exc:
        return failure(exc.message, exc.status_code, exc.details)
    return success(result, "Penyewaan buku berhasil dibuat dan stok telah diperbarui.", 201)


@rentals_bp.get("/<rental_id>")
@require_auth
def get_rental(rental_id):
    rental = storage.get_rental(rental_id)
    if not rental:
        return failure("Transaksi penyewaan tidak ditemukan.", 404)
    if g.current_user["role"] == "member" and rental["user_id"] != g.current_user["user_id"]:
        return failure("Akses ditolak. Member tidak boleh mengakses transaksi member lain.", 403)
    return success(rental, "Detail transaksi berhasil diambil.")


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

    existing = storage.get_rental(rental_id)
    if not existing:
        return failure("Transaksi penyewaan tidak ditemukan.", 404)

    new_user_id = body.get("user_id", existing["user_id"])
    new_book_id = body.get("book_id", existing["book_id"])
    if not isinstance(new_user_id, str) or not new_user_id.strip() or not isinstance(new_book_id, str) or not new_book_id.strip():
        return failure("user_id dan book_id harus berupa string yang tidak kosong.", 400)

    try:
        new_rental_date = parse_iso_date(body.get("rental_date", existing["rental_date"]), "rental_date")
        new_due_date = parse_iso_date(body.get("due_date", existing["due_date"]), "due_date")
    except ValueError as exc:
        return failure(str(exc), 400)
    if new_due_date < new_rental_date:
        return failure("due_date tidak boleh lebih awal daripada rental_date.", 400)

    try:
        result = storage.update_rental(
            rental_id, new_user_id.strip(), new_book_id.strip(), new_rental_date, new_due_date
        )
    except StorageError as exc:
        return failure(exc.message, exc.status_code, exc.details)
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

    try:
        result = storage.return_rental(rental_id, return_date, g.current_user)
    except StorageError as exc:
        return failure(exc.message, exc.status_code, exc.details)
    return success(result, "Pengembalian berhasil diproses dan stok buku telah diperbarui.")


@rentals_bp.delete("/<rental_id>")
@require_role("admin")
def delete_rental(rental_id):
    try:
        result = storage.delete_rental(rental_id)
    except StorageError as exc:
        return failure(exc.message, exc.status_code, exc.details)
    return success(result, "Transaksi berhasil dihapus. Jika transaksi masih aktif, stok buku telah dikembalikan.")
