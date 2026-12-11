"""Storage abstraction supporting PostgreSQL (Neon/Supabase) and in-memory fallback.

When DATABASE_URL is configured, all User, Book, Rental, and Revoked Token
records are persisted in PostgreSQL so data survives Vercel serverless cold
starts and scaling across function instances. When DATABASE_URL is not set
(such as local unit testing without a database), operations run against the
in-memory Python dictionaries in data.py.
"""
from datetime import date, datetime
import os
from threading import RLock

from werkzeug.security import check_password_hash, generate_password_hash

from data import (
    CREDENTIALS,
    INITIAL_STORE,
    REVOKED_TOKENS,
    STORE,
    STORE_LOCK,
    get_admin_email,
    get_admin_password,
)
from utils import current_rental_status, next_id, parse_iso_date, rental_view

try:
    import psycopg
    from psycopg.rows import dict_row
except ImportError:  # pragma: no cover - optional when psycopg is not installed
    psycopg = None
    dict_row = None


class StorageError(Exception):
    """Domain or persistence error mapped to a consistent HTTP JSON response."""

    def __init__(self, message, status_code=400, details=None):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.details = details


_PG_INIT_LOCK = RLock()
_PG_INITIALIZED_URL = None


def get_database_url():
    """Return normalized PostgreSQL connection URI from DATABASE_URL if set."""
    raw = os.environ.get("DATABASE_URL", "").strip()
    if raw.startswith("postgres://"):
        raw = "postgresql://" + raw[len("postgres://"):]
    return raw


def is_production_env():
    return (
        os.environ.get("APP_ENV", "").strip().lower() == "production"
        or os.environ.get("VERCEL_ENV", "").strip().lower() == "production"
    )


def is_postgres_enabled():
    return bool(get_database_url())


def _use_postgres():
    if is_postgres_enabled():
        return True
    if is_production_env():
        raise StorageError(
            "DATABASE_URL wajib dikonfigurasi pada environment production. Penyimpanan in-memory tidak diizinkan.",
            503,
        )
    return False


def _require_psycopg():
    if psycopg is None:
        raise RuntimeError(
            "DATABASE_URL diatur tetapi package 'psycopg' belum terpasang. "
            "Tambahkan psycopg[binary] ke requirements.txt."
        )


def _connect():
    _require_psycopg()
    db_url = get_database_url()
    # prepare_threshold=None ensures compatibility with Neon/Supabase PgBouncer transaction poolers.
    return psycopg.connect(db_url, row_factory=dict_row, prepare_threshold=None)


def _date_to_iso(value):
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    return str(value)


def _public_user_row(row):
    return {
        "user_id": row["user_id"],
        "full_name": row["full_name"],
        "email": row["email"],
        "phone_number": row["phone_number"],
        "address": row["address"],
        "role": row["role"],
        "account_status": row["account_status"],
    }


def _book_row(row):
    return {
        "book_id": row["book_id"],
        "title": row["title"],
        "author": row["author"],
        "category": row["category"],
        "isbn": row["isbn"],
        "publication_year": row["publication_year"],
        "total_copies": int(row["total_copies"]),
        "available_copies": int(row["available_copies"]),
        "is_active": bool(row["is_active"]),
    }


def _rental_row(row):
    rental_dict = {
        "rental_id": row["rental_id"],
        "user_id": row["user_id"],
        "book_id": row["book_id"],
        "rental_date": _date_to_iso(row["rental_date"]),
        "due_date": _date_to_iso(row["due_date"]),
        "return_date": _date_to_iso(row["return_date"]),
        "status": row["status"],
    }
    rental_dict["status"] = current_rental_status(rental_dict)
    rental_dict["user_name"] = row.get("user_name")
    rental_dict["user_email"] = row.get("user_email")
    rental_dict["book_title"] = row.get("book_title")
    rental_dict["book_author"] = row.get("book_author")
    rental_dict["book_category"] = row.get("book_category")
    return rental_dict


def _ensure_postgres_ready():
    global _PG_INITIALIZED_URL
    db_url = get_database_url()
    if not db_url:
        return
    if _PG_INITIALIZED_URL == db_url:
        return

    with _PG_INIT_LOCK:
        if _PG_INITIALIZED_URL == db_url:
            return
        with _connect() as conn:
            with conn.transaction():
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS app_meta (
                        key TEXT PRIMARY KEY,
                        value TEXT NOT NULL
                    )
                    """
                )
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS users (
                        user_id TEXT PRIMARY KEY,
                        full_name TEXT NOT NULL,
                        email TEXT NOT NULL,
                        phone_number TEXT NOT NULL DEFAULT '',
                        address TEXT NOT NULL DEFAULT '',
                        role TEXT NOT NULL CHECK (role IN ('admin', 'member')),
                        account_status TEXT NOT NULL CHECK (account_status IN ('active', 'inactive')),
                        password_hash TEXT NOT NULL,
                        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                    )
                    """
                )
                conn.execute(
                    "CREATE UNIQUE INDEX IF NOT EXISTS idx_users_email_lower ON users (LOWER(email))"
                )
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS books (
                        book_id TEXT PRIMARY KEY,
                        title TEXT NOT NULL,
                        author TEXT NOT NULL,
                        category TEXT NOT NULL,
                        isbn TEXT NOT NULL DEFAULT '',
                        publication_year INTEGER NULL,
                        total_copies INTEGER NOT NULL CHECK (total_copies >= 0),
                        available_copies INTEGER NOT NULL CHECK (available_copies >= 0 AND available_copies <= total_copies),
                        is_active BOOLEAN NOT NULL DEFAULT TRUE,
                        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                    )
                    """
                )
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS rentals (
                        rental_id TEXT PRIMARY KEY,
                        user_id TEXT NOT NULL REFERENCES users(user_id),
                        book_id TEXT NOT NULL REFERENCES books(book_id),
                        rental_date DATE NOT NULL,
                        due_date DATE NOT NULL,
                        return_date DATE NULL,
                        status TEXT NOT NULL,
                        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                    )
                    """
                )
                conn.execute(
                    "CREATE INDEX IF NOT EXISTS idx_rentals_user_id ON rentals (user_id)"
                )
                conn.execute(
                    "CREATE INDEX IF NOT EXISTS idx_rentals_book_id ON rentals (book_id)"
                )
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS revoked_tokens (
                        jti TEXT PRIMARY KEY,
                        revoked_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                    )
                    """
                )

                # Atomic one-time initial seed: prevents cold starts from re-seeding deleted/edited data.
                seed_claim = conn.execute(
                    """
                    INSERT INTO app_meta (key, value)
                    VALUES ('initial_seed_v1', 'done')
                    ON CONFLICT (key) DO NOTHING
                    RETURNING key
                    """
                ).fetchone()

                if seed_claim is not None:
                    is_prod = is_production_env()
                    if not is_prod:
                        sample_users = INITIAL_STORE["users"]
                        for uid, user in sample_users.items():
                            if user["role"] == "admin":
                                continue
                            conn.execute(
                                """
                                INSERT INTO users (
                                    user_id, full_name, email, phone_number, address,
                                    role, account_status, password_hash
                                )
                                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                                ON CONFLICT (user_id) DO NOTHING
                                """,
                                (
                                    uid,
                                    user["full_name"],
                                    user["email"].strip().lower(),
                                    user["phone_number"],
                                    user["address"],
                                    user["role"],
                                    user["account_status"],
                                    generate_password_hash("Member123!"),
                                ),
                            )

                    for bid, book in INITIAL_STORE["books"].items():
                        initial_available = book["total_copies"] if is_prod else book["available_copies"]
                        conn.execute(
                            """
                            INSERT INTO books (
                                book_id, title, author, category, isbn,
                                publication_year, total_copies, available_copies, is_active
                            )
                            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                            ON CONFLICT (book_id) DO NOTHING
                            """,
                            (
                                bid,
                                book["title"],
                                book["author"],
                                book["category"],
                                book["isbn"],
                                book["publication_year"],
                                book["total_copies"],
                                initial_available,
                                book["is_active"],
                            ),
                        )

                    # Admin account is always seeded from ADMIN_EMAIL and ADMIN_PASSWORD env vars if missing.
                    _seed_admin_if_missing(conn)

                    if not is_prod:
                        for rid, rental in INITIAL_STORE["rentals"].items():
                            conn.execute(
                                """
                                INSERT INTO rentals (
                                    rental_id, user_id, book_id, rental_date,
                                    due_date, return_date, status
                                )
                                VALUES (%s, %s, %s, %s, %s, %s, %s)
                                ON CONFLICT (rental_id) DO NOTHING
                                """,
                                (
                                    rid,
                                    rental["user_id"],
                                    rental["book_id"],
                                    rental["rental_date"],
                                    rental["due_date"],
                                    rental["return_date"],
                                    rental["status"],
                                ),
                            )
                else:
                    _seed_admin_if_missing(conn)

        _PG_INITIALIZED_URL = db_url


def _seed_admin_if_missing(conn):
    """Create the initial admin account only if no admin currently exists."""
    existing_admin = conn.execute(
        "SELECT 1 FROM users WHERE role = 'admin' LIMIT 1"
    ).fetchone()
    if existing_admin is not None:
        return

    admin_template = INITIAL_STORE["users"]["U002"]
    admin_email = get_admin_email()
    admin_password = get_admin_password()
    existing_ids = [r["user_id"] for r in conn.execute("SELECT user_id FROM users").fetchall()]
    admin_id = "U002" if "U002" not in existing_ids else next_id("U", existing_ids)
    conn.execute(
        """
        INSERT INTO users (
            user_id, full_name, email, phone_number, address,
            role, account_status, password_hash
        )
        VALUES (%s, %s, %s, %s, %s, 'admin', 'active', %s)
        ON CONFLICT (user_id) DO NOTHING
        """,
        (
            admin_id,
            admin_template["full_name"],
            admin_email,
            admin_template["phone_number"],
            admin_template["address"],
            generate_password_hash(admin_password),
        ),
    )


def reset_pg_state_cache():
    global _PG_INITIALIZED_URL
    _PG_INITIALIZED_URL = None


def check_storage_health():
    """Return current storage backend and connectivity diagnostics."""
    if not is_postgres_enabled():
        if is_production_env():
            return {
                "healthy": False,
                "message": "DATABASE_URL wajib dikonfigurasi pada environment production.",
                "storage": "unconfigured",
                "database_configured": False,
                "database_connected": False,
            }
        return {
            "healthy": True,
            "message": "API is healthy (development in-memory mode).",
            "storage": "in-memory-dictionary",
            "database_configured": False,
            "database_connected": False,
        }
    try:
        _ensure_postgres_ready()
        with _connect() as conn:
            conn.execute("SELECT 1").fetchone()
        return {
            "healthy": True,
            "message": "API is healthy and connected to PostgreSQL.",
            "storage": "postgresql",
            "database_configured": True,
            "database_connected": True,
        }
    except Exception as exc:  # pragma: no cover - exercised when DB unreachable
        return {
            "healthy": False,
            "message": "Database connection failed.",
            "storage": "postgresql",
            "database_configured": True,
            "database_connected": False,
            "database_error": str(exc),
        }


# ==================== TOKEN REVOCATION ====================
def is_token_revoked(jti):
    if _use_postgres():
        _ensure_postgres_ready()
        with _connect() as conn:
            row = conn.execute(
                "SELECT 1 FROM revoked_tokens WHERE jti = %s", (jti,)
            ).fetchone()
            return row is not None
    with STORE_LOCK:
        return jti in REVOKED_TOKENS


def revoke_token(jti):
    if _use_postgres():
        _ensure_postgres_ready()
        with _connect() as conn:
            with conn.transaction():
                conn.execute(
                    "INSERT INTO revoked_tokens (jti) VALUES (%s) ON CONFLICT (jti) DO NOTHING",
                    (jti,),
                )
        return
    with STORE_LOCK:
        REVOKED_TOKENS.add(jti)


# ==================== USERS ====================
def list_users(role=None, status=None, search=""):
    keyword = (search or "").strip().lower()
    if _use_postgres():
        _ensure_postgres_ready()
        with _connect() as conn:
            rows = conn.execute(
                """
                SELECT user_id, full_name, email, phone_number, address, role, account_status
                FROM users
                ORDER BY user_id ASC
                """
            ).fetchall()
        users = [_public_user_row(r) for r in rows]
    else:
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
    return users


def get_user(user_id):
    if _use_postgres():
        _ensure_postgres_ready()
        with _connect() as conn:
            row = conn.execute(
                """
                SELECT user_id, full_name, email, phone_number, address, role, account_status
                FROM users WHERE user_id = %s
                """,
                (user_id,),
            ).fetchone()
        return _public_user_row(row) if row else None
    with STORE_LOCK:
        user = STORE["users"].get(user_id)
        return dict(user) if user else None


def verify_user_credentials(email, password):
    normalized_email = email.strip().lower()
    if _use_postgres():
        _ensure_postgres_ready()
        with _connect() as conn:
            row = conn.execute(
                """
                SELECT user_id, full_name, email, phone_number, address, role, account_status, password_hash
                FROM users WHERE LOWER(email) = %s
                """,
                (normalized_email,),
            ).fetchone()
        if not row:
            raise StorageError("Email atau password salah.", 401)
        if row["account_status"] != "active":
            raise StorageError("Akun tidak aktif. Hubungi administrator.", 403)
        if not check_password_hash(row["password_hash"], password):
            raise StorageError("Email atau password salah.", 401)
        return _public_user_row(row)

    with STORE_LOCK:
        user = next(
            (item for item in STORE["users"].values()
             if item["email"].strip().lower() == normalized_email),
            None,
        )
        if not user:
            raise StorageError("Email atau password salah.", 401)
        if user["account_status"] != "active":
            raise StorageError("Akun tidak aktif. Hubungi administrator.", 403)
        password_hash = CREDENTIALS.get(user["user_id"])
        if not password_hash or not check_password_hash(password_hash, password):
            raise StorageError("Email atau password salah.", 401)
        return dict(user)


def create_user(user_data, password):
    normalized_email = user_data["email"].strip().lower()
    hashed = generate_password_hash(password)
    if _use_postgres():
        _ensure_postgres_ready()
        with _connect() as conn:
            with conn.transaction():
                dup = conn.execute(
                    "SELECT 1 FROM users WHERE LOWER(email) = %s",
                    (normalized_email,),
                ).fetchone()
                if dup:
                    raise StorageError("Email sudah terdaftar.", 409)
                existing_ids = [
                    r["user_id"] for r in conn.execute("SELECT user_id FROM users").fetchall()
                ]
                user_id = next_id("U", existing_ids)
                conn.execute(
                    """
                    INSERT INTO users (
                        user_id, full_name, email, phone_number, address,
                        role, account_status, password_hash
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        user_id,
                        user_data["full_name"],
                        normalized_email,
                        user_data["phone_number"],
                        user_data["address"],
                        user_data["role"],
                        user_data["account_status"],
                        hashed,
                    ),
                )
                return {
                    "user_id": user_id,
                    "full_name": user_data["full_name"],
                    "email": normalized_email,
                    "phone_number": user_data["phone_number"],
                    "address": user_data["address"],
                    "role": user_data["role"],
                    "account_status": user_data["account_status"],
                }

    with STORE_LOCK:
        dup = any(
            u["email"].strip().lower() == normalized_email
            for u in STORE["users"].values()
        )
        if dup:
            raise StorageError("Email sudah terdaftar.", 409)
        user_id = next_id("U", STORE["users"])
        user = {
            "user_id": user_id,
            "full_name": user_data["full_name"],
            "email": normalized_email,
            "phone_number": user_data["phone_number"],
            "address": user_data["address"],
            "role": user_data["role"],
            "account_status": user_data["account_status"],
        }
        STORE["users"][user_id] = user
        CREDENTIALS[user_id] = hashed
        return dict(user)


def update_user(user_id, updates, new_password=None):
    if _use_postgres():
        _ensure_postgres_ready()
        with _connect() as conn:
            with conn.transaction():
                row = conn.execute(
                    """
                    SELECT user_id, full_name, email, phone_number, address, role, account_status
                    FROM users WHERE user_id = %s FOR UPDATE
                    """,
                    (user_id,),
                ).fetchone()
                if not row:
                    raise StorageError("Pengguna tidak ditemukan.", 404)
                if "email" in updates:
                    norm_email = updates["email"].strip().lower()
                    dup = conn.execute(
                        "SELECT 1 FROM users WHERE LOWER(email) = %s AND user_id <> %s",
                        (norm_email, user_id),
                    ).fetchone()
                    if dup:
                        raise StorageError("Email sudah digunakan pengguna lain.", 409)
                    updates["email"] = norm_email

                merged = _public_user_row(row)
                merged.update(updates)
                if new_password is not None:
                    conn.execute(
                        """
                        UPDATE users
                        SET full_name = %s, email = %s, phone_number = %s,
                            address = %s, role = %s, account_status = %s, password_hash = %s
                        WHERE user_id = %s
                        """,
                        (
                            merged["full_name"],
                            merged["email"],
                            merged["phone_number"],
                            merged["address"],
                            merged["role"],
                            merged["account_status"],
                            generate_password_hash(new_password),
                            user_id,
                        ),
                    )
                else:
                    conn.execute(
                        """
                        UPDATE users
                        SET full_name = %s, email = %s, phone_number = %s,
                            address = %s, role = %s, account_status = %s
                        WHERE user_id = %s
                        """,
                        (
                            merged["full_name"],
                            merged["email"],
                            merged["phone_number"],
                            merged["address"],
                            merged["role"],
                            merged["account_status"],
                            user_id,
                        ),
                    )
                return merged

    with STORE_LOCK:
        user = STORE["users"].get(user_id)
        if not user:
            raise StorageError("Pengguna tidak ditemukan.", 404)
        if "email" in updates:
            norm_email = updates["email"].strip().lower()
            dup = any(
                uid != user_id and u["email"].strip().lower() == norm_email
                for uid, u in STORE["users"].items()
            )
            if dup:
                raise StorageError("Email sudah digunakan pengguna lain.", 409)
            updates["email"] = norm_email
        for field, value in updates.items():
            user[field] = value
        if new_password is not None:
            CREDENTIALS[user_id] = generate_password_hash(new_password)
        return dict(user)


def delete_or_deactivate_user(user_id):
    if _use_postgres():
        _ensure_postgres_ready()
        with _connect() as conn:
            with conn.transaction():
                row = conn.execute(
                    """
                    SELECT user_id, full_name, email, phone_number, address, role, account_status
                    FROM users WHERE user_id = %s FOR UPDATE
                    """,
                    (user_id,),
                ).fetchone()
                if not row:
                    raise StorageError("Pengguna tidak ditemukan.", 404)
                has_history = conn.execute(
                    "SELECT 1 FROM rentals WHERE user_id = %s LIMIT 1",
                    (user_id,),
                ).fetchone() is not None
                user_dict = _public_user_row(row)
                if has_history:
                    conn.execute(
                        "UPDATE users SET account_status = 'inactive' WHERE user_id = %s",
                        (user_id,),
                    )
                    user_dict["account_status"] = "inactive"
                    return user_dict, True
                conn.execute("DELETE FROM users WHERE user_id = %s", (user_id,))
                return user_dict, False

    with STORE_LOCK:
        user = STORE["users"].get(user_id)
        if not user:
            raise StorageError("Pengguna tidak ditemukan.", 404)
        has_history = any(r["user_id"] == user_id for r in STORE["rentals"].values())
        if has_history:
            user["account_status"] = "inactive"
            return dict(user), True
        deleted = STORE["users"].pop(user_id)
        CREDENTIALS.pop(user_id, None)
        return dict(deleted), False


# ==================== BOOKS ====================
def list_books(active_only=True, category="", availability="", search=""):
    keyword = (search or "").strip().lower()
    cat = (category or "").strip().lower()
    avail = (availability or "").strip().lower()

    if _use_postgres():
        _ensure_postgres_ready()
        with _connect() as conn:
            rows = conn.execute(
                """
                SELECT book_id, title, author, category, isbn, publication_year,
                       total_copies, available_copies, is_active
                FROM books
                ORDER BY book_id ASC
                """
            ).fetchall()
        books = [_book_row(r) for r in rows]
    else:
        with STORE_LOCK:
            books = [dict(b) for b in STORE["books"].values()]

    if active_only:
        books = [b for b in books if b["is_active"]]
    if cat:
        books = [b for b in books if b["category"].lower() == cat]
    if avail == "available":
        books = [b for b in books if b["available_copies"] > 0]
    elif avail in ("unavailable", "out_of_stock"):
        books = [b for b in books if b["available_copies"] <= 0]
    if keyword:
        books = [
            b for b in books
            if keyword in b["title"].lower()
            or keyword in b["author"].lower()
            or keyword in b["category"].lower()
            or keyword in str(b.get("isbn", "")).lower()
        ]
    return books


def get_book(book_id):
    if _use_postgres():
        _ensure_postgres_ready()
        with _connect() as conn:
            row = conn.execute(
                """
                SELECT book_id, title, author, category, isbn, publication_year,
                       total_copies, available_copies, is_active
                FROM books WHERE book_id = %s
                """,
                (book_id,),
            ).fetchone()
        return _book_row(row) if row else None
    with STORE_LOCK:
        book = STORE["books"].get(book_id)
        return dict(book) if book else None


def create_book(book_data):
    isbn = book_data.get("isbn", "").strip()
    if _use_postgres():
        _ensure_postgres_ready()
        with _connect() as conn:
            with conn.transaction():
                if isbn:
                    dup = conn.execute(
                        "SELECT 1 FROM books WHERE LOWER(TRIM(isbn)) = %s",
                        (isbn.lower(),),
                    ).fetchone()
                    if dup:
                        raise StorageError("ISBN sudah digunakan oleh buku lain.", 409)
                existing_ids = [
                    r["book_id"] for r in conn.execute("SELECT book_id FROM books").fetchall()
                ]
                book_id = next_id("B", existing_ids)
                conn.execute(
                    """
                    INSERT INTO books (
                        book_id, title, author, category, isbn,
                        publication_year, total_copies, available_copies, is_active
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        book_id,
                        book_data["title"],
                        book_data["author"],
                        book_data["category"],
                        isbn,
                        book_data["publication_year"],
                        book_data["total_copies"],
                        book_data["total_copies"],
                        book_data["is_active"],
                    ),
                )
                return {
                    "book_id": book_id,
                    "title": book_data["title"],
                    "author": book_data["author"],
                    "category": book_data["category"],
                    "isbn": isbn,
                    "publication_year": book_data["publication_year"],
                    "total_copies": book_data["total_copies"],
                    "available_copies": book_data["total_copies"],
                    "is_active": book_data["is_active"],
                }

    with STORE_LOCK:
        if isbn and any(
            str(b.get("isbn", "")).strip().lower() == isbn.lower()
            for b in STORE["books"].values()
        ):
            raise StorageError("ISBN sudah digunakan oleh buku lain.", 409)
        book_id = next_id("B", STORE["books"])
        book = {
            "book_id": book_id,
            "title": book_data["title"],
            "author": book_data["author"],
            "category": book_data["category"],
            "isbn": isbn,
            "publication_year": book_data["publication_year"],
            "total_copies": book_data["total_copies"],
            "available_copies": book_data["total_copies"],
            "is_active": book_data["is_active"],
        }
        STORE["books"][book_id] = book
        return dict(book)


def update_book(book_id, updates):
    if _use_postgres():
        _ensure_postgres_ready()
        with _connect() as conn:
            with conn.transaction():
                row = conn.execute(
                    """
                    SELECT book_id, title, author, category, isbn, publication_year,
                           total_copies, available_copies, is_active
                    FROM books WHERE book_id = %s FOR UPDATE
                    """,
                    (book_id,),
                ).fetchone()
                if not row:
                    raise StorageError("Buku tidak ditemukan.", 404)

                book = _book_row(row)
                if "isbn" in updates and updates["isbn"]:
                    dup = conn.execute(
                        "SELECT 1 FROM books WHERE LOWER(TRIM(isbn)) = %s AND book_id <> %s",
                        (updates["isbn"].lower(), book_id),
                    ).fetchone()
                    if dup:
                        raise StorageError("ISBN sudah digunakan oleh buku lain.", 409)

                borrowed_row = conn.execute(
                    "SELECT COUNT(*) AS cnt FROM rentals WHERE book_id = %s AND return_date IS NULL",
                    (book_id,),
                ).fetchone()
                borrowed_count = int(borrowed_row["cnt"])
                new_total = updates.get("total_copies", book["total_copies"])
                if new_total < borrowed_count:
                    raise StorageError(
                        "total_copies tidak boleh lebih kecil daripada jumlah buku yang sedang dipinjam.",
                        409,
                        {"currently_borrowed": borrowed_count},
                    )

                book.update(updates)
                if "total_copies" in updates:
                    book["total_copies"] = new_total
                    book["available_copies"] = new_total - borrowed_count

                conn.execute(
                    """
                    UPDATE books
                    SET title = %s, author = %s, category = %s, isbn = %s,
                        publication_year = %s, total_copies = %s,
                        available_copies = %s, is_active = %s
                    WHERE book_id = %s
                    """,
                    (
                        book["title"],
                        book["author"],
                        book["category"],
                        book["isbn"],
                        book["publication_year"],
                        book["total_copies"],
                        book["available_copies"],
                        book["is_active"],
                        book_id,
                    ),
                )
                return book

    with STORE_LOCK:
        book = STORE["books"].get(book_id)
        if not book:
            raise StorageError("Buku tidak ditemukan.", 404)
        if "isbn" in updates and updates["isbn"]:
            isbn_norm = updates["isbn"].lower()
            if any(
                bid != book_id and str(b.get("isbn", "")).strip().lower() == isbn_norm
                for bid, b in STORE["books"].items()
            ):
                raise StorageError("ISBN sudah digunakan oleh buku lain.", 409)
        borrowed_count = sum(
            1 for r in STORE["rentals"].values()
            if r["book_id"] == book_id and r["return_date"] is None
        )
        new_total = updates.get("total_copies", book["total_copies"])
        if new_total < borrowed_count:
            raise StorageError(
                "total_copies tidak boleh lebih kecil daripada jumlah buku yang sedang dipinjam.",
                409,
                {"currently_borrowed": borrowed_count},
            )
        for field, value in updates.items():
            book[field] = value
        if "total_copies" in updates:
            book["total_copies"] = new_total
            book["available_copies"] = new_total - borrowed_count
        return dict(book)


def delete_or_deactivate_book(book_id):
    if _use_postgres():
        _ensure_postgres_ready()
        with _connect() as conn:
            with conn.transaction():
                row = conn.execute(
                    """
                    SELECT book_id, title, author, category, isbn, publication_year,
                           total_copies, available_copies, is_active
                    FROM books WHERE book_id = %s FOR UPDATE
                    """,
                    (book_id,),
                ).fetchone()
                if not row:
                    raise StorageError("Buku tidak ditemukan.", 404)
                book = _book_row(row)
                has_history = conn.execute(
                    "SELECT 1 FROM rentals WHERE book_id = %s LIMIT 1",
                    (book_id,),
                ).fetchone() is not None
                if has_history:
                    conn.execute(
                        "UPDATE books SET is_active = FALSE WHERE book_id = %s",
                        (book_id,),
                    )
                    book["is_active"] = False
                    return book, True
                conn.execute("DELETE FROM books WHERE book_id = %s", (book_id,))
                return book, False

    with STORE_LOCK:
        book = STORE["books"].get(book_id)
        if not book:
            raise StorageError("Buku tidak ditemukan.", 404)
        has_history = any(r["book_id"] == book_id for r in STORE["rentals"].values())
        if has_history:
            book["is_active"] = False
            return dict(book), True
        deleted = STORE["books"].pop(book_id)
        return dict(deleted), False


# ==================== RENTALS ====================
_PG_RENTAL_JOIN = """
SELECT r.rental_id, r.user_id, r.book_id, r.rental_date, r.due_date, r.return_date, r.status,
       u.full_name AS user_name, u.email AS user_email,
       b.title AS book_title, b.author AS book_author, b.category AS book_category
FROM rentals r
LEFT JOIN users u ON u.user_id = r.user_id
LEFT JOIN books b ON b.book_id = r.book_id
"""


def list_rentals(user_id=None, status=None, search=""):
    keyword = (search or "").strip().lower()
    if _use_postgres():
        _ensure_postgres_ready()
        with _connect() as conn:
            rows = conn.execute(_PG_RENTAL_JOIN + " ORDER BY r.rental_id ASC").fetchall()
        rentals = [_rental_row(r) for r in rows]
    else:
        with STORE_LOCK:
            rentals = [rental_view(r, STORE) for r in STORE["rentals"].values()]

    if user_id:
        rentals = [r for r in rentals if r["user_id"] == user_id]
    if status:
        rentals = [r for r in rentals if r["status"] == status]
    if keyword:
        rentals = [
            r for r in rentals
            if keyword in r["rental_id"].lower()
            or keyword in str(r.get("user_name") or "").lower()
            or keyword in str(r.get("book_title") or "").lower()
        ]
    return rentals


def get_rental(rental_id):
    if _use_postgres():
        _ensure_postgres_ready()
        with _connect() as conn:
            row = conn.execute(
                _PG_RENTAL_JOIN + " WHERE r.rental_id = %s",
                (rental_id,),
            ).fetchone()
        return _rental_row(row) if row else None
    with STORE_LOCK:
        rental = STORE["rentals"].get(rental_id)
        return rental_view(rental, STORE) if rental else None


def _validate_in_memory_references(user_id, book_id):
    user = STORE["users"].get(user_id)
    if not user:
        raise StorageError("Pengguna tidak ditemukan.", 404)
    if user["account_status"] != "active":
        raise StorageError("Hanya pengguna dengan account_status active yang dapat menyewa buku.", 409)
    book = STORE["books"].get(book_id)
    if not book:
        raise StorageError("Buku tidak ditemukan.", 404)
    if not book["is_active"]:
        raise StorageError("Buku sedang tidak aktif dan tidak dapat disewa.", 409)
    return user, book


def create_rental(user_id, book_id, rental_date, due_date):
    if _use_postgres():
        _ensure_postgres_ready()
        with _connect() as conn:
            with conn.transaction():
                user = conn.execute(
                    "SELECT user_id, full_name, email, account_status FROM users WHERE user_id = %s FOR UPDATE",
                    (user_id,),
                ).fetchone()
                if not user:
                    raise StorageError("Pengguna tidak ditemukan.", 404)
                if user["account_status"] != "active":
                    raise StorageError("Hanya pengguna dengan account_status active yang dapat menyewa buku.", 409)

                book = conn.execute(
                    "SELECT book_id, title, author, category, available_copies, is_active FROM books WHERE book_id = %s FOR UPDATE",
                    (book_id,),
                ).fetchone()
                if not book:
                    raise StorageError("Buku tidak ditemukan.", 404)
                if not book["is_active"]:
                    raise StorageError("Buku sedang tidak aktif dan tidak dapat disewa.", 409)
                if int(book["available_copies"]) <= 0:
                    raise StorageError("Stok buku tidak tersedia untuk disewa.", 409)

                existing_ids = [
                    r["rental_id"] for r in conn.execute("SELECT rental_id FROM rentals").fetchall()
                ]
                rental_id = next_id("R", existing_ids)
                conn.execute(
                    """
                    INSERT INTO rentals (rental_id, user_id, book_id, rental_date, due_date, return_date, status)
                    VALUES (%s, %s, %s, %s, %s, NULL, 'borrowed')
                    """,
                    (rental_id, user_id, book_id, rental_date, due_date),
                )
                conn.execute(
                    "UPDATE books SET available_copies = available_copies - 1 WHERE book_id = %s",
                    (book_id,),
                )
                row = conn.execute(
                    _PG_RENTAL_JOIN + " WHERE r.rental_id = %s",
                    (rental_id,),
                ).fetchone()
                return _rental_row(row)

    with STORE_LOCK:
        _, book = _validate_in_memory_references(user_id, book_id)
        if book["available_copies"] <= 0:
            raise StorageError("Stok buku tidak tersedia untuk disewa.", 409)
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
        return rental_view(rental, STORE)


def update_rental(rental_id, user_id, book_id, rental_date, due_date):
    if _use_postgres():
        _ensure_postgres_ready()
        with _connect() as conn:
            with conn.transaction():
                rental = conn.execute(
                    "SELECT * FROM rentals WHERE rental_id = %s FOR UPDATE",
                    (rental_id,),
                ).fetchone()
                if not rental:
                    raise StorageError("Transaksi penyewaan tidak ditemukan.", 404)
                if rental["return_date"] is not None:
                    raise StorageError("Transaksi yang sudah dikembalikan tidak dapat diperbarui.", 409)

                user = conn.execute(
                    "SELECT user_id, account_status FROM users WHERE user_id = %s",
                    (user_id,),
                ).fetchone()
                if not user:
                    raise StorageError("Pengguna tidak ditemukan.", 404)
                if user["account_status"] != "active":
                    raise StorageError("Hanya pengguna dengan account_status active yang dapat menyewa buku.", 409)

                new_book = conn.execute(
                    "SELECT book_id, available_copies, total_copies, is_active FROM books WHERE book_id = %s FOR UPDATE",
                    (book_id,),
                ).fetchone()
                if not new_book:
                    raise StorageError("Buku tidak ditemukan.", 404)
                if not new_book["is_active"]:
                    raise StorageError("Buku sedang tidak aktif dan tidak dapat disewa.", 409)

                old_book_id = rental["book_id"]
                if book_id != old_book_id:
                    if int(new_book["available_copies"]) <= 0:
                        raise StorageError("Stok buku pengganti tidak tersedia.", 409)
                    old_book = conn.execute(
                        "SELECT book_id, available_copies, total_copies FROM books WHERE book_id = %s FOR UPDATE",
                        (old_book_id,),
                    ).fetchone()
                    if old_book:
                        if int(old_book["available_copies"]) >= int(old_book["total_copies"]):
                            raise StorageError("Stok buku lama tidak konsisten.", 409)
                        conn.execute(
                            "UPDATE books SET available_copies = available_copies + 1 WHERE book_id = %s",
                            (old_book_id,),
                        )
                    conn.execute(
                        "UPDATE books SET available_copies = available_copies - 1 WHERE book_id = %s",
                        (book_id,),
                    )

                conn.execute(
                    """
                    UPDATE rentals
                    SET user_id = %s, book_id = %s, rental_date = %s, due_date = %s
                    WHERE rental_id = %s
                    """,
                    (user_id, book_id, rental_date, due_date, rental_id),
                )
                row = conn.execute(
                    _PG_RENTAL_JOIN + " WHERE r.rental_id = %s",
                    (rental_id,),
                ).fetchone()
                return _rental_row(row)

    with STORE_LOCK:
        rental = STORE["rentals"].get(rental_id)
        if not rental:
            raise StorageError("Transaksi penyewaan tidak ditemukan.", 404)
        if rental["return_date"] is not None:
            raise StorageError("Transaksi yang sudah dikembalikan tidak dapat diperbarui.", 409)

        _, new_book = _validate_in_memory_references(user_id, book_id)
        old_book_id = rental["book_id"]
        if book_id != old_book_id:
            if new_book["available_copies"] <= 0:
                raise StorageError("Stok buku pengganti tidak tersedia.", 409)
            old_book = STORE["books"].get(old_book_id)
            if old_book:
                if old_book["available_copies"] >= old_book["total_copies"]:
                    raise StorageError("Stok buku lama tidak konsisten.", 409)
                old_book["available_copies"] += 1
            new_book["available_copies"] -= 1

        rental["user_id"] = user_id
        rental["book_id"] = book_id
        rental["rental_date"] = rental_date.isoformat()
        rental["due_date"] = due_date.isoformat()
        return rental_view(rental, STORE)


def return_rental(rental_id, return_date, acting_user):
    if _use_postgres():
        _ensure_postgres_ready()
        with _connect() as conn:
            with conn.transaction():
                rental = conn.execute(
                    "SELECT * FROM rentals WHERE rental_id = %s FOR UPDATE",
                    (rental_id,),
                ).fetchone()
                if not rental:
                    raise StorageError("Transaksi penyewaan tidak ditemukan.", 404)
                if acting_user["role"] == "member" and rental["user_id"] != acting_user["user_id"]:
                    raise StorageError("Akses ditolak. Member hanya dapat mengembalikan buku miliknya sendiri.", 403)
                if rental["return_date"] is not None:
                    raise StorageError("Buku pada transaksi ini sudah dikembalikan.", 409)
                r_date = parse_iso_date(_date_to_iso(rental["rental_date"]), "rental_date")
                if return_date < r_date:
                    raise StorageError("return_date tidak boleh lebih awal daripada rental_date.", 400)

                book = conn.execute(
                    "SELECT book_id, available_copies, total_copies FROM books WHERE book_id = %s FOR UPDATE",
                    (rental["book_id"],),
                ).fetchone()
                if not book:
                    raise StorageError("Data buku terkait transaksi tidak ditemukan.", 409)
                if int(book["available_copies"]) >= int(book["total_copies"]):
                    raise StorageError("Stok tidak dapat ditambah karena sudah mencapai total_copies.", 409)

                conn.execute(
                    "UPDATE rentals SET return_date = %s, status = 'returned' WHERE rental_id = %s",
                    (return_date, rental_id),
                )
                conn.execute(
                    "UPDATE books SET available_copies = available_copies + 1 WHERE book_id = %s",
                    (rental["book_id"],),
                )
                row = conn.execute(
                    _PG_RENTAL_JOIN + " WHERE r.rental_id = %s",
                    (rental_id,),
                ).fetchone()
                return _rental_row(row)

    with STORE_LOCK:
        rental = STORE["rentals"].get(rental_id)
        if not rental:
            raise StorageError("Transaksi penyewaan tidak ditemukan.", 404)
        if acting_user["role"] == "member" and rental["user_id"] != acting_user["user_id"]:
            raise StorageError("Akses ditolak. Member hanya dapat mengembalikan buku miliknya sendiri.", 403)
        if rental["return_date"] is not None:
            raise StorageError("Buku pada transaksi ini sudah dikembalikan.", 409)
        r_date = parse_iso_date(rental["rental_date"], "rental_date")
        if return_date < r_date:
            raise StorageError("return_date tidak boleh lebih awal daripada rental_date.", 400)
        book = STORE["books"].get(rental["book_id"])
        if not book:
            raise StorageError("Data buku terkait transaksi tidak ditemukan.", 409)
        if book["available_copies"] >= book["total_copies"]:
            raise StorageError("Stok tidak dapat ditambah karena sudah mencapai total_copies.", 409)
        rental["return_date"] = return_date.isoformat()
        rental["status"] = "returned"
        book["available_copies"] += 1
        return rental_view(rental, STORE)


def delete_rental(rental_id):
    if _use_postgres():
        _ensure_postgres_ready()
        with _connect() as conn:
            with conn.transaction():
                row = conn.execute(
                    _PG_RENTAL_JOIN + " WHERE r.rental_id = %s",
                    (rental_id,),
                ).fetchone()
                if not row:
                    raise StorageError("Transaksi penyewaan tidak ditemukan.", 404)
                rental_snapshot = _rental_row(row)
                if row["return_date"] is None:
                    book = conn.execute(
                        "SELECT book_id, available_copies, total_copies FROM books WHERE book_id = %s FOR UPDATE",
                        (row["book_id"],),
                    ).fetchone()
                    if book and int(book["available_copies"]) < int(book["total_copies"]):
                        conn.execute(
                            "UPDATE books SET available_copies = available_copies + 1 WHERE book_id = %s",
                            (row["book_id"],),
                        )
                conn.execute("DELETE FROM rentals WHERE rental_id = %s", (rental_id,))
                return rental_snapshot

    with STORE_LOCK:
        rental = STORE["rentals"].get(rental_id)
        if not rental:
            raise StorageError("Transaksi penyewaan tidak ditemukan.", 404)
        if rental["return_date"] is None:
            book = STORE["books"].get(rental["book_id"])
            if book and book["available_copies"] < book["total_copies"]:
                book["available_copies"] += 1
        deleted = STORE["rentals"].pop(rental_id)
        return rental_view(deleted, STORE)
