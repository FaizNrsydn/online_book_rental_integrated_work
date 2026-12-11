"""Flask application serving both the BOOKRENT front-end and REST API."""
from datetime import datetime, timezone
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = Path(__file__).resolve().parent
# Load local .env files before importing modules that read environment configuration.
# override=False ensures platform environment variables (e.g. Vercel) take precedence.
load_dotenv(ROOT_DIR / ".env", override=False)
load_dotenv(BACKEND_DIR / ".env", override=False)

from flask import Flask, jsonify, request, send_from_directory  # noqa: E402

from routes.auth import auth_bp  # noqa: E402
from routes.books import books_bp  # noqa: E402
from routes.rentals import rentals_bp  # noqa: E402
from routes.users import users_bp  # noqa: E402
from security import resolve_secret_key  # noqa: E402
import storage  # noqa: E402

FRONTEND_DIR = ROOT_DIR / "frontend"

DEFAULT_CORS_ORIGINS = (
    "http://localhost:5000,http://127.0.0.1:5000,"
    "http://localhost:3000,http://127.0.0.1:3000,"
    "http://localhost:8080,http://127.0.0.1:8080"
)


def _parse_cors_origins():
    raw = os.environ.get("CORS_ALLOWED_ORIGINS", DEFAULT_CORS_ORIGINS)
    return [origin.strip().rstrip("/") for origin in raw.split(",") if origin.strip()]


def create_app():
    app = Flask(
        __name__,
        static_folder=str(FRONTEND_DIR),
        static_url_path="/static",
    )
    app.config["JSON_SORT_KEYS"] = False
    app.config["SECRET_KEY"] = resolve_secret_key()
    app.config["TOKEN_MAX_AGE"] = int(os.environ.get("TOKEN_MAX_AGE", str(60 * 60 * 24 * 7)))

    allowed_origins = _parse_cors_origins()

    @app.before_request
    def handle_cors_preflight():
        if request.method == "OPTIONS" and request.path.startswith("/api"):
            return ("", 204)

    @app.after_request
    def add_cors_headers(response):
        origin = request.headers.get("Origin", "").rstrip("/")
        request_origin = request.host_url.rstrip("/")
        if "*" in allowed_origins:
            response.headers["Access-Control-Allow-Origin"] = "*"
        elif origin and (origin in allowed_origins or origin == request_origin):
            response.headers["Access-Control-Allow-Origin"] = origin
            response.headers["Vary"] = "Origin"
        response.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, PATCH, DELETE, OPTIONS"
        response.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization, X-Auth-Token"
        return response

    app.register_blueprint(auth_bp)
    app.register_blueprint(users_bp)
    app.register_blueprint(books_bp)
    app.register_blueprint(rentals_bp)

    @app.get("/config.js")
    @app.get("/team-data.js")
    @app.get("/app.js")
    @app.get("/styles.css")
    def root_frontend_assets():
        filename = request.path.lstrip("/")
        return send_from_directory(FRONTEND_DIR, filename)

    @app.get("/assets/<path:filename>")
    def frontend_assets_dir(filename):
        return send_from_directory(FRONTEND_DIR / "assets", filename)

    @app.get("/")
    @app.get("/login")
    @app.get("/register")
    @app.get("/team")
    @app.get("/dashboard")
    @app.get("/catalog")
    @app.get("/books/<book_id>")
    @app.get("/my-rentals")
    @app.get("/admin")
    @app.get("/admin/dashboard")
    @app.get("/admin/users")
    @app.get("/admin/books")
    @app.get("/admin/rentals")
    def spa_index(book_id=None):
        return send_from_directory(FRONTEND_DIR, "index.html")

    @app.get("/api/health")
    def health():
        db_info = storage.check_storage_health()
        healthy = db_info["healthy"]
        status_code = 200 if healthy else 503
        return jsonify({
            "success": healthy,
            "status": "healthy" if healthy else "unhealthy",
            "message": db_info.pop("message"),
            "timestamp": datetime.now(timezone.utc).isoformat(),
            **db_info,
        }), status_code

    @app.get("/api")
    def api_index():
        return jsonify({
            "success": True,
            "message": "Online Book Rental System API is running.",
            "endpoints": [
                "/api/health",
                "/api/auth/register",
                "/api/auth/login",
                "/api/auth/logout",
                "/api/auth/me",
                "/api/users",
                "/api/books",
                "/api/rentals",
            ],
        })

    @app.errorhandler(storage.StorageError)
    def handle_storage_error(err):
        payload = {"success": False, "message": err.message}
        if err.details is not None:
            payload["details"] = err.details
        return jsonify(payload), err.status_code

    @app.errorhandler(404)
    def not_found(_error):
        if not request.path.startswith("/api"):
            return send_from_directory(FRONTEND_DIR, "index.html")
        return jsonify({"success": False, "message": "Endpoint tidak ditemukan."}), 404

    @app.errorhandler(405)
    def method_not_allowed(_error):
        return jsonify({"success": False, "message": "HTTP method tidak diizinkan untuk endpoint ini."}), 405

    @app.errorhandler(500)
    def internal_error(_error):
        return jsonify({"success": False, "message": "Terjadi kesalahan internal pada server."}), 500

    return app


app = create_app()

if __name__ == "__main__":
    host = os.environ.get("FLASK_HOST", "0.0.0.0")
    port = int(os.environ.get("FLASK_PORT", "5000"))
    debug = os.environ.get("FLASK_DEBUG", "false").lower() in ("true", "1", "yes")
    app.run(host=host, port=port, debug=debug)
