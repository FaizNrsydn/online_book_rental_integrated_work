"""Book catalog and admin Book CRUD endpoints."""
from flask import Blueprint, request

from security import get_optional_user, require_role
import storage
from storage import StorageError
from utils import allowed_fields, failure, get_json_body, success

books_bp = Blueprint("books", __name__, url_prefix="/api/books")
BOOK_FIELDS = {
    "title", "author", "category", "isbn", "publication_year", "total_copies", "is_active"
}


def _to_nonnegative_int(value, field):
    if isinstance(value, bool):
        raise ValueError(f"{field} harus berupa bilangan bulat nonnegatif.")
    try:
        number = int(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field} harus berupa bilangan bulat nonnegatif.") from exc
    if number < 0 or str(number) != str(value).strip():
        raise ValueError(f"{field} harus berupa bilangan bulat nonnegatif.")
    return number


@books_bp.get("")
def list_books():
    keyword = request.args.get("search", "")
    category = request.args.get("category", "")
    availability = request.args.get("availability", "")
    requested_active_only = request.args.get("active_only", "true").lower() in ("true", "1", "yes")

    current_user = get_optional_user()
    is_admin = current_user is not None and current_user.get("role") == "admin"
    active_only = True if not is_admin else requested_active_only

    books = storage.list_books(
        active_only=active_only,
        category=category,
        availability=availability,
        search=keyword,
    )
    return success(books, "Katalog buku berhasil diambil.")


@books_bp.post("")
@require_role("admin")
def create_book():
    body = get_json_body(request)
    if body is None:
        return failure("Body harus berupa objek JSON.", 400)
    unknown = allowed_fields(body, BOOK_FIELDS | {"available_copies"})
    if unknown:
        return failure("Terdapat atribut yang tidak dikenal.", 400, {"unknown_fields": unknown})
    for field in ("title", "author", "category"):
        if not isinstance(body.get(field), str) or not body[field].strip():
            return failure(f"{field} wajib diisi.", 400)

    try:
        total = _to_nonnegative_int(body.get("total_copies", 1), "total_copies")
        available = _to_nonnegative_int(body.get("available_copies", total), "available_copies")
        year = body.get("publication_year")
        if year is not None and year != "":
            year = _to_nonnegative_int(year, "publication_year")
        else:
            year = None
    except ValueError as exc:
        return failure(str(exc), 400)
    if available != total:
        return failure("Saat buku ditambahkan, available_copies harus sama dengan total_copies karena belum ada transaksi peminjaman.", 400)
    isbn_value = body.get("isbn", "")
    isbn = "" if isbn_value is None else str(isbn_value).strip()
    is_active = body.get("is_active", True)
    if not isinstance(is_active, bool):
        return failure("is_active harus bernilai true atau false.", 400)

    try:
        book = storage.create_book({
            "title": body["title"].strip(),
            "author": body["author"].strip(),
            "category": body["category"].strip(),
            "isbn": isbn,
            "publication_year": year,
            "total_copies": total,
            "is_active": is_active,
        })
    except StorageError as exc:
        return failure(exc.message, exc.status_code, exc.details)
    return success(book, "Buku berhasil ditambahkan.", 201)


@books_bp.get("/<book_id>")
def get_book(book_id):
    current_user = get_optional_user()
    is_admin = current_user is not None and current_user.get("role") == "admin"
    book = storage.get_book(book_id)
    if not book or (not book["is_active"] and not is_admin):
        return failure("Buku tidak ditemukan.", 404)
    return success(book, "Detail buku berhasil diambil.")


@books_bp.put("/<book_id>")
@require_role("admin")
def update_book(book_id):
    body = get_json_body(request)
    if body is None:
        return failure("Body harus berupa objek JSON.", 400)
    if "available_copies" in body:
        return failure("available_copies dikelola otomatis oleh transaksi penyewaan/pengembalian dan tidak dapat diubah langsung.", 400)
    unknown = allowed_fields(body, BOOK_FIELDS)
    if unknown:
        return failure("Terdapat atribut yang tidak dikenal.", 400, {"unknown_fields": unknown})
    if not body:
        return failure("Minimal satu atribut harus dikirim untuk diperbarui.", 400)

    for field in ("title", "author", "category"):
        if field in body and (not isinstance(body[field], str) or not body[field].strip()):
            return failure(f"{field} tidak boleh kosong.", 400)
    if "is_active" in body and not isinstance(body["is_active"], bool):
        return failure("is_active harus bernilai true atau false.", 400)

    updates = {}
    for field in ("title", "author", "category"):
        if field in body:
            updates[field] = body[field].strip()
    if "isbn" in body:
        updates["isbn"] = "" if body["isbn"] is None else str(body["isbn"]).strip()
    if "is_active" in body:
        updates["is_active"] = body["is_active"]
    if "total_copies" in body:
        try:
            updates["total_copies"] = _to_nonnegative_int(body["total_copies"], "total_copies")
        except ValueError as exc:
            return failure(str(exc), 400)
    if "publication_year" in body:
        if body["publication_year"] is not None and body["publication_year"] != "":
            try:
                updates["publication_year"] = _to_nonnegative_int(body["publication_year"], "publication_year")
            except ValueError as exc:
                return failure(str(exc), 400)
        else:
            updates["publication_year"] = None

    try:
        updated = storage.update_book(book_id, updates)
    except StorageError as exc:
        return failure(exc.message, exc.status_code, exc.details)
    return success(updated, "Data buku berhasil diperbarui.")


@books_bp.delete("/<book_id>")
@require_role("admin")
def delete_book(book_id):
    try:
        book, was_deactivated = storage.delete_or_deactivate_book(book_id)
    except StorageError as exc:
        return failure(exc.message, exc.status_code, exc.details)
    if was_deactivated:
        return success(book, "Buku memiliki riwayat transaksi sehingga dinonaktifkan, bukan dihapus.")
    return success(book, "Buku berhasil dihapus.")
