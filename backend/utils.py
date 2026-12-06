"""Shared helpers for API responses, validation, IDs, and rental status."""
from datetime import date, datetime
from flask import jsonify


def success(data=None, message="Request berhasil.", status=200, **extra):
    payload = {"success": True, "message": message, "data": data}
    payload.update(extra)
    return jsonify(payload), status


def failure(message, status=400, details=None):
    payload = {"success": False, "message": message}
    if details is not None:
        payload["details"] = details
    return jsonify(payload), status


def get_json_body(request):
    """Return a JSON object; reject arrays, strings, and malformed bodies."""
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return None
    return body


def next_id(prefix, records):
    """Generate the next sequential ID, e.g. U001, B001, or R001."""
    numbers = []
    for key in records:
        if isinstance(key, str) and key.startswith(prefix):
            suffix = key[len(prefix):]
            if suffix.isdigit():
                numbers.append(int(suffix))
    return f"{prefix}{(max(numbers, default=0) + 1):03d}"


def parse_iso_date(value, field_name):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} harus menggunakan format YYYY-MM-DD.")
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError as exc:
        raise ValueError(f"{field_name} tidak valid. Gunakan format YYYY-MM-DD.") from exc


def current_rental_status(rental):
    if rental.get("return_date"):
        return "returned"
    due = parse_iso_date(rental["due_date"], "due_date")
    return "overdue" if due < date.today() else "borrowed"


def rental_view(rental, store):
    """Return a rental record with computed status and related display names."""
    result = dict(rental)
    result["status"] = current_rental_status(rental)
    user = store["users"].get(rental["user_id"])
    book = store["books"].get(rental["book_id"])
    result["user_name"] = user["full_name"] if user else None
    result["user_email"] = user["email"] if user else None
    result["book_title"] = book["title"] if book else None
    result["book_author"] = book["author"] if book else None
    result["book_category"] = book["category"] if book else None
    return result


def allowed_fields(body, allowed):
    return sorted(set(body.keys()) - set(allowed))
