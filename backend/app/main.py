from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any

# Ensure project root is on sys.path even when running `python backend/app/main.py`
PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

try:
    from dotenv import load_dotenv

    load_dotenv(PROJECT_ROOT / ".env")
except ImportError:
    pass

from flask import Flask, jsonify, request, send_from_directory
from werkzeug.exceptions import HTTPException

from backend.app.database import get_db_path, init_db
from backend.app.routes.auth import auth_bp
from backend.app.routes.notes import notes_bp
from backend.app.routes.tags import tags_bp

FRONTEND_DIR = PROJECT_ROOT / "frontend"


def create_app(test_config: dict[str, Any] | None = None) -> Flask:
    """Application factory for the Personal Knowledge Vault backend."""
    app = Flask(
        __name__,
        static_folder=str(FRONTEND_DIR),
        static_url_path="",
    )

    app.config.from_mapping(
        SECRET_KEY=os.getenv("SECRET_KEY", "dev-vault-secret-change-in-production"),
        DATABASE_PATH=str(get_db_path()),
        SEED_DB=True,
        MAX_CONTENT_LENGTH=2 * 1024 * 1024,  # 2 MB max request payload
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        JSON_SORT_KEYS=False,
    )

    if test_config:
        app.config.update(test_config)

    init_db(
        db_path=app.config["DATABASE_PATH"],
        seed=bool(app.config.get("SEED_DB", True)),
    )

    app.register_blueprint(auth_bp)
    app.register_blueprint(notes_bp)
    app.register_blueprint(tags_bp)

    @app.get("/api/health")
    def health_check() -> Any:
        return jsonify({"status": "ok", "service": "personal-knowledge-vault"}), 200

    @app.get("/")
    def serve_frontend() -> Any:
        index_file = FRONTEND_DIR / "index.html"
        if not index_file.exists():
            return jsonify(
                {
                    "message": "Personal Knowledge Vault API is running.",
                    "hint": "Add frontend/index.html to load the web interface.",
                }
            ), 200
        return send_from_directory(FRONTEND_DIR, "index.html")

    @app.errorhandler(404)
    def handle_not_found(exc: HTTPException) -> Any:
        if request.path.startswith("/api/"):
            return jsonify({"error": "Requested API endpoint was not found."}), 404
        index_file = FRONTEND_DIR / "index.html"
        if index_file.exists():
            return send_from_directory(FRONTEND_DIR, "index.html")
        return jsonify({"error": "Resource not found."}), 404

    @app.errorhandler(405)
    def handle_method_not_allowed(exc: HTTPException) -> Any:
        return jsonify({"error": "HTTP method not allowed for this endpoint."}), 405

    @app.errorhandler(413)
    def handle_payload_too_large(exc: HTTPException) -> Any:
        return jsonify({"error": "Request payload is too large."}), 413

    @app.errorhandler(500)
    def handle_server_error(exc: Exception) -> Any:
        return jsonify({"error": "An unexpected internal server error occurred."}), 500

    return app


if __name__ == "__main__":
    flask_app = create_app()
    port = int(os.getenv("PORT", "5000"))
    debug = os.getenv("FLASK_DEBUG", "1").lower() in ("1", "true", "yes")
    flask_app.run(host="127.0.0.1", port=port, debug=debug)