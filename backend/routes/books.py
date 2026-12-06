"""Book catalog and admin Book CRUD endpoints."""
from flask import Blueprint, request

from data import STORE, STORE_LOCK
from security import get_optional_user, require_role
from utils import allowed_fields, failure, get_json_body, next_id, success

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


def _isbn_exists(isbn, exclude_id=None):
    if not isbn:
        return False
    normalized = str(isbn).strip().lower()
    return any(
        book_id != exclude_id and str(book.get("isbn", "")).strip().lower() == normalized
        for book_id, book in STORE["books"].items()
    )


@books_bp.get("")
def list_books():
    keyword = request.args.get("search", "").strip().lower()
    category = request.args.get("category", "").strip()
    availability = request.args.get("availability", "").strip().lower()
    requested_active_only = request.args.get("active_only", "true").lower() in ("true", "1", "yes")

    current_user = get_optional_user()
    is_admin = current_user is not None and current_user.get("role") == "admin"
    active_only = True if not is_admin else requested_active_only

    with STORE_LOCK:
        books = [dict(b) for b in STORE["books"].values()]

    if active_only:
        books = [b for b in books if b["is_active"]]
    if category:
        books = [b for b in books if b["category"].lower() == category.lower()]
    if availability == "available":
        books = [b for b in books if b["available_copies"] > 0]
    elif availability in ("unavailable", "out_of_stock"):
        books = [b for b in books if b["available_copies"] <= 0]
    if keyword:
        books = [
            b for b in books
            if keyword in b["title"].lower()
            or keyword in b["author"].lower()
            or keyword in b["category"].lower()
            or keyword in str(b.get("isbn", "")).lower()
        ]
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

    with STORE_LOCK:
        if _isbn_exists(isbn):
            return failure("ISBN sudah digunakan oleh buku lain.", 409)
        book_id = next_id("B", STORE["books"])
        book = {
            "book_id": book_id,
            "title": body["title"].strip(),
            "author": body["author"].strip(),
            "category": body["category"].strip(),
            "isbn": isbn,
            "publication_year": year,
            "total_copies": total,
            "available_copies": total,
            "is_active": is_active,
        }
        STORE["books"][book_id] = book
    return success(dict(book), "Buku berhasil ditambahkan.", 201)


@books_bp.get("/<book_id>")
def get_book(book_id):
    current_user = get_optional_user()
    is_admin = current_user is not None and current_user.get("role") == "admin"
    with STORE_LOCK:
        book = STORE["books"].get(book_id)
        if not book or (not book["is_active"] and not is_admin):
            return failure("Buku tidak ditemukan.", 404)
        return success(dict(book), "Detail buku berhasil diambil.")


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

    with STORE_LOCK:
        book = STORE["books"].get(book_id)
        if not book:
            return failure("Buku tidak ditemukan.", 404)
        for field in ("title", "author", "category"):
            if field in body and (not isinstance(body[field], str) or not body[field].strip()):
                return failure(f"{field} tidak boleh kosong.", 400)
        if "is_active" in body and not isinstance(body["is_active"], bool):
            return failure("is_active harus bernilai true atau false.", 400)
        if "isbn" in body:
            isbn = "" if body["isbn"] is None else str(body["isbn"]).strip()
            if _isbn_exists(isbn, exclude_id=book_id):
                return failure("ISBN sudah digunakan oleh buku lain.", 409)
        else:
            isbn = book["isbn"]

        new_total = book["total_copies"]
        if "total_copies" in body:
            try:
                new_total = _to_nonnegative_int(body["total_copies"], "total_copies")
            except ValueError as exc:
                return failure(str(exc), 400)
        borrowed_count = sum(
            1 for rental in STORE["rentals"].values()
            if rental["book_id"] == book_id and rental["return_date"] is None
        )
        if new_total < borrowed_count:
            return failure(
                "total_copies tidak boleh lebih kecil daripada jumlah buku yang sedang dipinjam.",
                409,
                {"currently_borrowed": borrowed_count},
            )
        if "publication_year" in body and body["publication_year"] is not None and body["publication_year"] != "":
            try:
                body["publication_year"] = _to_nonnegative_int(body["publication_year"], "publication_year")
            except ValueError as exc:
                return failure(str(exc), 400)
        elif "publication_year" in body and body["publication_year"] == "":
            body["publication_year"] = None

        for field in ("title", "author", "category"):
            if field in body:
                book[field] = body[field].strip()
        if "isbn" in body:
            book["isbn"] = isbn
        if "publication_year" in body:
            book["publication_year"] = body["publication_year"]
        if "is_active" in body:
            book["is_active"] = body["is_active"]
        if "total_copies" in body:
            book["total_copies"] = new_total
            book["available_copies"] = new_total - borrowed_count
        updated = dict(book)
    return success(updated, "Data buku berhasil diperbarui.")


@books_bp.delete("/<book_id>")
@require_role("admin")
def delete_book(book_id):
    with STORE_LOCK:
        book = STORE["books"].get(book_id)
        if not book:
            return failure("Buku tidak ditemukan.", 404)
        has_history = any(r["book_id"] == book_id for r in STORE["rentals"].values())
        if has_history:
            book["is_active"] = False
            return success(dict(book), "Buku memiliki riwayat transaksi sehingga dinonaktifkan, bukan dihapus.")
        deleted = STORE["books"].pop(book_id)
    return success(deleted, "Buku berhasil dihapus.")
