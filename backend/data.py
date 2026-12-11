"""Initial seed definitions and in-memory fallback store for BOOKRENT.

In serverless production (Vercel), persistent data is stored in PostgreSQL
via storage.py when DATABASE_URL is configured. When DATABASE_URL is omitted
(such as local unit testing), STORE/CREDENTIALS/REVOKED_TOKENS act as an
in-memory fallback.
"""
from copy import deepcopy
from datetime import date, timedelta
import os
from threading import RLock
from werkzeug.security import generate_password_hash


def get_admin_email():
    """Return initial admin email from ADMIN_EMAIL env var or default."""
    return os.environ.get("ADMIN_EMAIL", "admin@example.com").strip().lower() or "admin@example.com"


def get_admin_password():
    """Return initial admin password from ADMIN_PASSWORD env var; required in production."""
    password = os.environ.get("ADMIN_PASSWORD", "").strip()
    if password:
        return password
    is_prod = (
        os.environ.get("APP_ENV", "").strip().lower() == "production"
        or os.environ.get("VERCEL_ENV", "").strip().lower() == "production"
    )
    if is_prod:
        raise RuntimeError("ADMIN_PASSWORD wajib diatur pada environment production.")
    return "Admin123!"  # Kredensial demo lokal saja; jangan gunakan di production.


def _build_initial_store():
    today = date.today()
    return {
        "users": {
            "U001": {
                "user_id": "U001",
                "full_name": "Putri",
                "email": "putri@example.com",
                "phone_number": "081234567890",
                "address": "Cilacap, Indonesia",
                "role": "member",
                "account_status": "active",
            },
            "U002": {
                "user_id": "U002",
                "full_name": "Admin Perpustakaan",
                "email": get_admin_email(),
                "phone_number": "081234567891",
                "address": "Purwokerto, Indonesia",
                "role": "admin",
                "account_status": "active",
            },
            "U003": {
                "user_id": "U003",
                "full_name": "Dimas Pratama",
                "email": "dimas@example.com",
                "phone_number": "081234567892",
                "address": "Bandung, Indonesia",
                "role": "member",
                "account_status": "active",
            },
            "U004": {
                "user_id": "U004",
                "full_name": "Siti Rahma",
                "email": "siti@example.com",
                "phone_number": "081234567893",
                "address": "Yogyakarta, Indonesia",
                "role": "member",
                "account_status": "inactive",
            },
        },
        "books": {
            "B001": {
                "book_id": "B001",
                "title": "Clean Code",
                "author": "Robert C. Martin",
                "category": "Programming",
                "isbn": "9780132350884",
                "publication_year": 2008,
                "total_copies": 5,
                "available_copies": 5,
                "is_active": True,
            },
            "B002": {
                "book_id": "B002",
                "title": "Atomic Habits",
                "author": "James Clear",
                "category": "Self Development",
                "isbn": "9780735211292",
                "publication_year": 2018,
                "total_copies": 3,
                "available_copies": 2,
                "is_active": True,
            },
            "B003": {
                "book_id": "B003",
                "title": "Python Crash Course",
                "author": "Eric Matthes",
                "category": "Programming",
                "isbn": "9781718502703",
                "publication_year": 2023,
                "total_copies": 4,
                "available_copies": 4,
                "is_active": True,
            },
            "B004": {
                "book_id": "B004",
                "title": "Cloud Computing Fundamentals",
                "author": "Thomas Erl",
                "category": "Cloud Computing",
                "isbn": "9780133387520",
                "publication_year": 2013,
                "total_copies": 4,
                "available_copies": 3,
                "is_active": True,
            },
            "B005": {
                "book_id": "B005",
                "title": "Designing Data-Intensive Applications",
                "author": "Martin Kleppmann",
                "category": "Database",
                "isbn": "9781449373320",
                "publication_year": 2017,
                "total_copies": 2,
                "available_copies": 1,
                "is_active": True,
            },
            "B006": {
                "book_id": "B006",
                "title": "The Pragmatic Programmer",
                "author": "David Thomas",
                "category": "Programming",
                "isbn": "9780135957059",
                "publication_year": 2019,
                "total_copies": 3,
                "available_copies": 3,
                "is_active": True,
            },
        },
        "rentals": {
            "R001": {
                "rental_id": "R001",
                "user_id": "U001",
                "book_id": "B002",
                "rental_date": (today - timedelta(days=10)).isoformat(),
                "due_date": (today - timedelta(days=3)).isoformat(),
                "return_date": None,
                "status": "overdue",
            },
            "R002": {
                "rental_id": "R002",
                "user_id": "U001",
                "book_id": "B004",
                "rental_date": (today - timedelta(days=2)).isoformat(),
                "due_date": (today + timedelta(days=5)).isoformat(),
                "return_date": None,
                "status": "borrowed",
            },
            "R003": {
                "rental_id": "R003",
                "user_id": "U001",
                "book_id": "B003",
                "rental_date": (today - timedelta(days=20)).isoformat(),
                "due_date": (today - timedelta(days=13)).isoformat(),
                "return_date": (today - timedelta(days=14)).isoformat(),
                "status": "returned",
            },
            "R004": {
                "rental_id": "R004",
                "user_id": "U003",
                "book_id": "B005",
                "rental_date": (today - timedelta(days=1)).isoformat(),
                "due_date": (today + timedelta(days=6)).isoformat(),
                "return_date": None,
                "status": "borrowed",
            },
            "R005": {
                "rental_id": "R005",
                "user_id": "U003",
                "book_id": "B006",
                "rental_date": (today - timedelta(days=35)).isoformat(),
                "due_date": (today - timedelta(days=28)).isoformat(),
                "return_date": (today - timedelta(days=29)).isoformat(),
                "status": "returned",
            },
        },
    }


def _build_initial_credentials():
    is_prod = (
        os.environ.get("APP_ENV", "").strip().lower() == "production"
        or os.environ.get("VERCEL_ENV", "").strip().lower() == "production"
    )
    creds = {"U002": generate_password_hash(get_admin_password())}
    if not is_prod:
        creds.update({
            "U001": generate_password_hash("Member123!"),
            "U003": generate_password_hash("Member123!"),
            "U004": generate_password_hash("Member123!"),
        })
    return creds


INITIAL_STORE = _build_initial_store()
INITIAL_CREDENTIALS = _build_initial_credentials()

STORE = deepcopy(INITIAL_STORE)
CREDENTIALS = deepcopy(INITIAL_CREDENTIALS)
REVOKED_TOKENS = set()
STORE_LOCK = RLock()


def reset_store():
    """Restore sample records, demo credentials, and token blacklist; used by tests."""
    with STORE_LOCK:
        fresh = _build_initial_store()
        STORE.clear()
        STORE.update(fresh)
        CREDENTIALS.clear()
        CREDENTIALS.update(_build_initial_credentials())
        REVOKED_TOKENS.clear()
