"""In-memory data store for Online Book Rental System.

The assignment prohibits a database. User, Book, and Rental records are kept
in Python dictionaries and reset when the Flask process restarts.
Credentials and revoked tokens are kept separately so password hashes are never
returned by the User CRUD endpoints.
"""
from copy import deepcopy
import os
from datetime import date, timedelta
from threading import RLock
from werkzeug.security import generate_password_hash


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
                "email": "admin@example.com",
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


INITIAL_STORE = _build_initial_store()

# Demo credentials for the seeded users. Password hashes are never exposed
# through /api/users or other public User responses.
_admin_password = os.environ.get("ADMIN_PASSWORD")
if os.environ.get("APP_ENV", "development").lower() == "production" and not _admin_password:
    raise RuntimeError("ADMIN_PASSWORD wajib diatur pada environment production.")
if not _admin_password:
    _admin_password = "Admin123!"  # Kredensial demo lokal saja; jangan gunakan di production.

INITIAL_CREDENTIALS = {
    "U001": generate_password_hash("Member123!"),
    "U002": generate_password_hash(_admin_password),
    "U003": generate_password_hash("Member123!"),
    "U004": generate_password_hash("Member123!"),
}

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
        CREDENTIALS.update(deepcopy(INITIAL_CREDENTIALS))
        REVOKED_TOKENS.clear()
