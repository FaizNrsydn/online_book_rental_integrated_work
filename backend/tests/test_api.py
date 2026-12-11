from datetime import date, timedelta
import json
import os
from pathlib import Path
import re
import unittest
from unittest.mock import patch

from app import app
from data import get_admin_password, reset_store, STORE
from security import resolve_secret_key
import storage


class OnlineBookRentalAPITestCase(unittest.TestCase):
    def setUp(self):
        reset_store()
        app.config["TESTING"] = True
        self.client = app.test_client()

    def _login(self, email, password):
        res = self.client.post("/api/auth/login", json={"email": email, "password": password})
        self.assertEqual(res.status_code, 200, res.get_json())
        payload = res.get_json()
        return payload["token"], payload["data"]

    def _auth_headers(self, token):
        return {"Authorization": f"Bearer {token}"}

    # ==================== HEALTH, SPA & CORS ====================
    def test_health_endpoint(self):
        response = self.client.get("/api/health")
        self.assertEqual(response.status_code, 200)
        body = response.get_json()
        self.assertTrue(body["success"])
        self.assertEqual(body["status"], "healthy")
        self.assertEqual(body["storage"], "in-memory-dictionary")

    def test_frontend_spa_routes_and_assets_served_by_flask(self):
        spa_routes = [
            "/",
            "/login",
            "/register",
            "/team",
            "/dashboard",
            "/catalog",
            "/books/B001",
            "/my-rentals",
            "/admin/dashboard",
            "/admin/users",
            "/admin/books",
            "/admin/rentals",
        ]
        for path in spa_routes:
            with self.client.get(path) as res:
                self.assertEqual(res.status_code, 200, f"Route {path} failed")
                self.assertIn(b"BOOKRENT", res.data)

        for asset in (
            "/config.js",
            "/team-data.js",
            "/app.js",
            "/styles.css",
            "/assets/member-placeholder.svg",
            "/static/app.js",
            "/static/styles.css",
        ):
            with self.client.get(asset) as res:
                self.assertEqual(res.status_code, 200, f"Asset {asset} failed")

        unknown_api = self.client.get("/api/nonexistent")
        self.assertEqual(unknown_api.status_code, 404)
        self.assertFalse(unknown_api.get_json()["success"])

    def test_cors_allowlist_and_preflight(self):
        allowed = self.client.get("/api/health", headers={"Origin": "http://localhost:8080"})
        self.assertEqual(allowed.headers.get("Access-Control-Allow-Origin"), "http://localhost:8080")

        disallowed = self.client.get("/api/health", headers={"Origin": "http://evil.example.com"})
        self.assertIsNone(disallowed.headers.get("Access-Control-Allow-Origin"))

        preflight = self.client.options("/api/books", headers={"Origin": "http://localhost:8080"})
        self.assertEqual(preflight.status_code, 204)
        self.assertIn("Authorization", preflight.headers.get("Access-Control-Allow-Headers", ""))

    # ==================== AUTHENTICATION & AUTHORIZATION ====================
    def test_seeded_admin_and_member_login_and_me(self):
        admin_token, admin_user = self._login("admin@example.com", "Admin123!")
        self.assertEqual(admin_user["role"], "admin")
        self.assertNotIn("password", admin_user)
        self.assertNotIn("password_hash", admin_user)

        me_res = self.client.get("/api/auth/me", headers=self._auth_headers(admin_token))
        self.assertEqual(me_res.status_code, 200)
        self.assertEqual(me_res.get_json()["data"]["user_id"], "U002")

        member_token, member_user = self._login("putri@example.com", "Member123!")
        self.assertEqual(member_user["role"], "member")
        me_member = self.client.get("/api/auth/me", headers=self._auth_headers(member_token))
        self.assertEqual(me_member.status_code, 200)
        self.assertEqual(me_member.get_json()["data"]["user_id"], "U001")

    def test_register_login_failure_and_logout_revocation(self):
        mismatch = self.client.post("/api/auth/register", json={
            "full_name": "Budi Santoso",
            "email": "budi@example.com",
            "phone_number": "081200000001",
            "address": "Purwokerto",
            "password": "BudiPass123!",
            "confirm_password": "DifferentPassword!",
        })
        self.assertEqual(mismatch.status_code, 400)

        payload = {
            "full_name": "Budi Santoso",
            "email": "budi@example.com",
            "phone_number": "081200000001",
            "address": "Purwokerto",
            "password": "BudiPass123!",
            "confirm_password": "BudiPass123!",
        }
        created = self.client.post("/api/auth/register", json=payload)
        self.assertEqual(created.status_code, 201)
        self.assertEqual(created.get_json()["data"]["role"], "member")
        self.assertTrue(created.get_json().get("token"))

        duplicate = self.client.post("/api/auth/register", json=payload)
        self.assertEqual(duplicate.status_code, 409)

        token, logged_user = self._login("budi@example.com", "BudiPass123!")
        self.assertEqual(logged_user["email"], "budi@example.com")

        bad_login = self.client.post("/api/auth/login", json={"email": "budi@example.com", "password": "wrong-password"})
        self.assertEqual(bad_login.status_code, 401)

        inactive_login = self.client.post("/api/auth/login", json={"email": "siti@example.com", "password": "Member123!"})
        self.assertEqual(inactive_login.status_code, 403)

        logout_res = self.client.post("/api/auth/logout", headers=self._auth_headers(token))
        self.assertEqual(logout_res.status_code, 200)

        after_logout = self.client.get("/api/auth/me", headers=self._auth_headers(token))
        self.assertEqual(after_logout.status_code, 401)

    def test_role_based_access_restrictions(self):
        # Unauthenticated checks
        self.assertEqual(self.client.get("/api/auth/me").status_code, 401)
        self.assertEqual(self.client.get("/api/users").status_code, 401)
        self.assertEqual(self.client.get("/api/rentals").status_code, 401)
        self.assertEqual(self.client.post("/api/books", json={"title": "X", "author": "Y", "category": "Z"}).status_code, 401)

        member_token, _ = self._login("putri@example.com", "Member123!")
        headers = self._auth_headers(member_token)

        # Member cannot access admin endpoints
        self.assertEqual(self.client.get("/api/users", headers=headers).status_code, 403)
        self.assertEqual(self.client.post("/api/users", json={"full_name": "X", "email": "x@example.com"}, headers=headers).status_code, 403)
        self.assertEqual(self.client.put("/api/users/U001", json={"full_name": "X"}, headers=headers).status_code, 403)
        self.assertEqual(self.client.delete("/api/users/U003", headers=headers).status_code, 403)
        self.assertEqual(self.client.post("/api/books", json={"title": "X", "author": "Y", "category": "Z"}, headers=headers).status_code, 403)
        self.assertEqual(self.client.put("/api/books/B001", json={"title": "X"}, headers=headers).status_code, 403)
        self.assertEqual(self.client.delete("/api/books/B001", headers=headers).status_code, 403)
        self.assertEqual(self.client.put("/api/rentals/R001", json={"due_date": "2027-01-01"}, headers=headers).status_code, 403)
        self.assertEqual(self.client.delete("/api/rentals/R001", headers=headers).status_code, 403)

        # Member cannot access or mutate another member's rentals (U003 / R004)
        self.assertEqual(self.client.get("/api/rentals?user_id=U003", headers=headers).status_code, 403)
        self.assertEqual(self.client.get("/api/rentals/R004", headers=headers).status_code, 403)
        self.assertEqual(self.client.post("/api/rentals", json={"user_id": "U003", "book_id": "B001"}, headers=headers).status_code, 403)
        self.assertEqual(self.client.patch("/api/rentals/R004/return", json={}, headers=headers).status_code, 403)

        # Member listing rentals only returns own rentals
        own_rentals = self.client.get("/api/rentals", headers=headers)
        self.assertEqual(own_rentals.status_code, 200)
        self.assertTrue(all(r["user_id"] == "U001" for r in own_rentals.get_json()["data"]))

    # ==================== USER CRUD ====================
    def test_admin_user_crud_and_safe_delete_or_deactivate(self):
        admin_token, _ = self._login("admin@example.com", "Admin123!")
        headers = self._auth_headers(admin_token)

        payload = {
            "full_name": "Budi Santoso",
            "email": "budi@example.com",
            "phone_number": "081200000001",
            "address": "Purwokerto",
            "role": "member",
        }
        first = self.client.post("/api/users", json=payload, headers=headers)
        second = self.client.post("/api/users", json=payload, headers=headers)
        self.assertEqual(first.status_code, 201)
        self.assertEqual(second.status_code, 409)
        new_user_id = first.get_json()["data"]["user_id"]

        # Read & filter
        listed = self.client.get("/api/users?role=member&search=budi", headers=headers)
        self.assertEqual(listed.status_code, 200)
        self.assertEqual(len(listed.get_json()["data"]), 1)

        # Update
        updated = self.client.put(f"/api/users/{new_user_id}", json={"phone_number": "089999999999", "account_status": "inactive"}, headers=headers)
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.get_json()["data"]["account_status"], "inactive")

        # Delete user with NO rental history -> removed permanently
        deleted_clean = self.client.delete(f"/api/users/{new_user_id}", headers=headers)
        self.assertEqual(deleted_clean.status_code, 200)
        self.assertNotIn(new_user_id, STORE["users"])

        # Delete user WITH rental history (U001) -> deactivated instead
        deactivated = self.client.delete("/api/users/U001", headers=headers)
        self.assertEqual(deactivated.status_code, 200)
        self.assertIn("U001", STORE["users"])
        self.assertEqual(STORE["users"]["U001"]["account_status"], "inactive")

        # Admin cannot delete self
        self_del = self.client.delete("/api/users/U002", headers=headers)
        self.assertEqual(self_del.status_code, 409)

    # ==================== BOOK CRUD, SEARCH & FILTER ====================
    def test_book_crud_search_filter_and_deactivate(self):
        admin_token, _ = self._login("admin@example.com", "Admin123!")
        headers = self._auth_headers(admin_token)

        # Search and filter
        search_res = self.client.get("/api/books?search=clean")
        self.assertEqual(search_res.status_code, 200)
        self.assertEqual(len(search_res.get_json()["data"]), 1)
        self.assertEqual(search_res.get_json()["data"][0]["book_id"], "B001")

        cat_res = self.client.get("/api/books?category=Database")
        self.assertEqual(cat_res.status_code, 200)
        self.assertEqual(len(cat_res.get_json()["data"]), 1)

        # Create book & reject duplicate ISBN
        new_book = {
            "title": "Fluent Python",
            "author": "Luciano Ramalho",
            "category": "Programming",
            "isbn": "9781492056355",
            "publication_year": 2022,
            "total_copies": 4,
        }
        created = self.client.post("/api/books", json=new_book, headers=headers)
        self.assertEqual(created.status_code, 201)
        new_book_id = created.get_json()["data"]["book_id"]

        dup_isbn = self.client.post("/api/books", json={**new_book, "title": "Other"}, headers=headers)
        self.assertEqual(dup_isbn.status_code, 409)

        # Update book
        updated = self.client.put(f"/api/books/{new_book_id}", json={"total_copies": 6}, headers=headers)
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.get_json()["data"]["available_copies"], 6)

        # Delete book without rental history -> deleted
        del_unused = self.client.delete(f"/api/books/{new_book_id}", headers=headers)
        self.assertEqual(del_unused.status_code, 200)
        self.assertNotIn(new_book_id, STORE["books"])

        # Delete book WITH rental history (B002) -> deactivated
        del_used = self.client.delete("/api/books/B002", headers=headers)
        self.assertEqual(del_used.status_code, 200)
        self.assertIn("B002", STORE["books"])
        self.assertFalse(STORE["books"]["B002"]["is_active"])

        # Public catalog hides inactive books; admin can see with active_only=false
        pub_ids = [b["book_id"] for b in self.client.get("/api/books").get_json()["data"]]
        self.assertNotIn("B002", pub_ids)
        adm_ids = [b["book_id"] for b in self.client.get("/api/books?active_only=false", headers=headers).get_json()["data"]]
        self.assertIn("B002", adm_ids)

    # ==================== RENTAL BUSINESS LOGIC ====================
    def test_rental_lifecycle_stock_and_overdue_detection(self):
        member_token, _ = self._login("putri@example.com", "Member123!")
        admin_token, _ = self._login("admin@example.com", "Admin123!")
        member_headers = self._auth_headers(member_token)
        admin_headers = self._auth_headers(admin_token)

        # Seeded R001 is past due_date -> overdue detected dynamically
        r001 = self.client.get("/api/rentals/R001", headers=member_headers)
        self.assertEqual(r001.status_code, 200)
        self.assertEqual(r001.get_json()["data"]["status"], "overdue")

        # Create rental reduces stock by 1 and sets 7-day default due date
        initial_stock = STORE["books"]["B001"]["available_copies"]
        create = self.client.post("/api/rentals", json={"user_id": "U001", "book_id": "B001"}, headers=member_headers)
        self.assertEqual(create.status_code, 201)
        rental_data = create.get_json()["data"]
        rental_id = rental_data["rental_id"]
        expected_due = (date.fromisoformat(rental_data["rental_date"]) + timedelta(days=7)).isoformat()
        self.assertEqual(rental_data["due_date"], expected_due)
        self.assertEqual(STORE["books"]["B001"]["available_copies"], initial_stock - 1)

        # Admin updates rental book -> adjusts stock on old and new book
        b003_before = STORE["books"]["B003"]["available_copies"]
        upd = self.client.put(f"/api/rentals/{rental_id}", json={"book_id": "B003"}, headers=admin_headers)
        self.assertEqual(upd.status_code, 200)
        self.assertEqual(STORE["books"]["B001"]["available_copies"], initial_stock)
        self.assertEqual(STORE["books"]["B003"]["available_copies"], b003_before - 1)

        # Return restores stock
        returned = self.client.patch(f"/api/rentals/{rental_id}/return", json={}, headers=member_headers)
        self.assertEqual(returned.status_code, 200)
        self.assertEqual(returned.get_json()["data"]["status"], "returned")
        self.assertIsNotNone(returned.get_json()["data"]["return_date"])
        self.assertEqual(STORE["books"]["B003"]["available_copies"], b003_before)

        # Cannot return twice
        second_return = self.client.patch(f"/api/rentals/{rental_id}/return", json={}, headers=member_headers)
        self.assertEqual(second_return.status_code, 409)

        # Delete active rental restores stock
        create2 = self.client.post("/api/rentals", json={"user_id": "U001", "book_id": "B001"}, headers=member_headers)
        rental2_id = create2.get_json()["data"]["rental_id"]
        self.assertEqual(STORE["books"]["B001"]["available_copies"], initial_stock - 1)
        deleted = self.client.delete(f"/api/rentals/{rental2_id}", headers=admin_headers)
        self.assertEqual(deleted.status_code, 200)
        self.assertEqual(STORE["books"]["B001"]["available_copies"], initial_stock)

    def test_inactive_user_and_zero_stock_cannot_rent(self):
        admin_token, _ = self._login("admin@example.com", "Admin123!")
        member_token, _ = self._login("putri@example.com", "Member123!")
        admin_headers = self._auth_headers(admin_token)
        member_headers = self._auth_headers(member_token)

        # Zero stock rejection
        STORE["books"]["B001"]["available_copies"] = 0
        no_stock = self.client.post("/api/rentals", json={"user_id": "U001", "book_id": "B001"}, headers=member_headers)
        self.assertEqual(no_stock.status_code, 409)

        # Inactive user rejection (admin attempts to rent for U004 inactive user)
        inactive_rent = self.client.post("/api/rentals", json={"user_id": "U004", "book_id": "B003"}, headers=admin_headers)
        self.assertEqual(inactive_rent.status_code, 409)

    # ==================== VERCEL SERVICES & POSTGRES ADAPTER ====================
    def test_vercel_backend_entrypoint_and_same_origin_cors(self):
        root_dir = Path(__file__).resolve().parent.parent.parent
        self.assertFalse((root_dir / "render.yaml").exists(), "Legacy render.yaml must be removed to avoid duplicate backend detection")
        entry_path = root_dir / "backend" / "app.py"
        self.assertTrue(entry_path.exists())

        res = self.client.get(
            "/api/health",
            base_url="https://onlinebookrentalintegratedwork-fron.vercel.app",
            headers={"Origin": "https://onlinebookrentalintegratedwork-fron.vercel.app"},
        )
        self.assertEqual(res.status_code, 200)
        self.assertEqual(
            res.headers.get("Access-Control-Allow-Origin"),
            "https://onlinebookrentalintegratedwork-fron.vercel.app",
        )

    def test_root_vercel_services_and_frontend_assets(self):
        root_dir = Path(__file__).resolve().parent.parent.parent
        vercel_cfg = json.loads((root_dir / "vercel.json").read_text(encoding="utf-8"))

        services = vercel_cfg.get("services", {})
        self.assertEqual(services.get("frontend", {}).get("root"), "frontend/")
        self.assertIsNone(services.get("frontend", {}).get("framework"))
        self.assertEqual(services.get("backend", {}).get("root"), "backend/")
        self.assertEqual(services.get("backend", {}).get("framework"), "flask")
        self.assertEqual(services.get("backend", {}).get("entrypoint"), "app:app")

        rewrites = vercel_cfg.get("rewrites", [])
        self.assertGreaterEqual(len(rewrites), 5)

        def _resolve_rewrite(path):
            for rule in rewrites:
                pattern = "^" + rule["source"].replace("(.*)", ".*") + "$"
                if re.match(pattern, path):
                    return rule["destination"]
            return None

        self.assertEqual(_resolve_rewrite("/api/health"), {"service": "backend"})
        self.assertEqual(_resolve_rewrite("/api/auth/login"), {"service": "backend"})
        self.assertEqual(_resolve_rewrite("/api"), {"service": "backend"})
        for asset_path in ("/styles.css", "/app.js", "/config.js", "/team-data.js", "/assets/member-placeholder.svg"):
            self.assertEqual(_resolve_rewrite(asset_path), {"service": "frontend"})
            self.assertTrue((root_dir / "frontend" / asset_path.lstrip("/")).exists())
        for spa_path in ("/", "/catalog", "/team", "/login", "/register", "/admin/dashboard", "/admin/users"):
            self.assertEqual(_resolve_rewrite(spa_path), {"service": "frontend", "path": "/index.html"})

        fe_vercel = json.loads((root_dir / "frontend" / "vercel.json").read_text(encoding="utf-8"))
        self.assertEqual(len(fe_vercel.get("rewrites", [])), 1)

    def test_production_env_guards_and_no_silent_inmemory_fallback(self):
        with patch.dict(os.environ, {"APP_ENV": "production", "SECRET_KEY": "", "ADMIN_PASSWORD": "", "DATABASE_URL": ""}, clear=False):
            with self.assertRaises(RuntimeError):
                resolve_secret_key()
            with self.assertRaises(RuntimeError):
                get_admin_password()

            health_res = self.client.get("/api/health")
            self.assertEqual(health_res.status_code, 503)
            health_json = health_res.get_json()
            self.assertFalse(health_json["success"])
            self.assertEqual(health_json["status"], "unhealthy")
            self.assertEqual(health_json["storage"], "unconfigured")

            books_res = self.client.get("/api/books")
            self.assertEqual(books_res.status_code, 503)
            self.assertFalse(books_res.get_json()["success"])

        class _FakeCursor:
            def __init__(self, row=None):
                self._row = row

            def fetchone(self):
                return self._row

            def fetchall(self):
                return []

        class _FakeTx:
            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

        class _FakeConn:
            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

            def transaction(self):
                return _FakeTx()

            def execute(self, sql, _params=None):
                if "INSERT INTO app_meta" in sql:
                    return _FakeCursor(None)
                if "SELECT 1 FROM users WHERE role = 'admin'" in sql:
                    return _FakeCursor({"?column?": 1})
                if "SELECT 1" in sql:
                    return _FakeCursor({"?column?": 1})
                return _FakeCursor(None)

        storage.reset_pg_state_cache()
        try:
            with patch.dict(os.environ, {"DATABASE_URL": "postgres://user:pass@ep-demo.neon.tech/neondb?sslmode=require"}):
                self.assertTrue(storage.is_postgres_enabled())
                self.assertTrue(storage.get_database_url().startswith("postgresql://"))
                with patch.object(storage, "_connect", return_value=_FakeConn()):
                    health = storage.check_storage_health()
                    self.assertEqual(health["storage"], "postgresql")
                    self.assertTrue(health["database_configured"])
                    self.assertTrue(health["database_connected"])
        finally:
            storage.reset_pg_state_cache()

    def test_demo_accounts_not_seeded_in_production(self):
        from data import _build_initial_credentials

        with patch.dict(
            os.environ,
            {"APP_ENV": "production", "ADMIN_EMAIL": "prodadmin@bookrent.test", "ADMIN_PASSWORD": "StrongProdPassword!99"},
            clear=False,
        ):
            creds = _build_initial_credentials()
            self.assertEqual(set(creds.keys()), {"U002"})

        executed = []

        class _SeedFakeCursor:
            def __init__(self, row=None):
                self._row = row

            def fetchone(self):
                return self._row

            def fetchall(self):
                return []

        class _SeedFakeTx:
            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

        class _SeedFakeConn:
            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

            def transaction(self):
                return _SeedFakeTx()

            def execute(self, sql, params=None):
                executed.append((sql, params))
                if "INSERT INTO app_meta" in sql:
                    return _SeedFakeCursor({"key": "initial_seed_v1"})
                if "SELECT 1 FROM users WHERE role = 'admin'" in sql:
                    return _SeedFakeCursor(None)
                return _SeedFakeCursor(None)

        storage.reset_pg_state_cache()
        try:
            with patch.dict(
                os.environ,
                {
                    "APP_ENV": "production",
                    "DATABASE_URL": "postgresql://user:pass@ep-demo.neon.tech/neondb?sslmode=require",
                    "ADMIN_EMAIL": "prodadmin@bookrent.test",
                    "ADMIN_PASSWORD": "StrongProdPassword!99",
                },
                clear=False,
            ):
                with patch.object(storage, "_connect", return_value=_SeedFakeConn()):
                    storage._ensure_postgres_ready()
        finally:
            storage.reset_pg_state_cache()

        user_inserts = [params for sql, params in executed if "INSERT INTO users" in sql]
        rental_inserts = [params for sql, params in executed if "INSERT INTO rentals" in sql]
        self.assertEqual(len(user_inserts), 1)
        self.assertEqual(user_inserts[0][2], "prodadmin@bookrent.test")
        self.assertEqual(len(rental_inserts), 0)


if __name__ == "__main__":
    unittest.main()
