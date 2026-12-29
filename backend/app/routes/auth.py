from __future__ import annotations

import sqlite3
from functools import wraps
from typing import Any, Callable

from flask import Blueprint, current_app, g, jsonify, request, session
from werkzeug.security import check_password_hash, generate_password_hash

from backend.app.database import get_db_connection
from backend.app.models.note import create_user, get_user_by_email, get_user_by_id
from backend.app.schemas.note import ValidationError, validate_auth_payload

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")


def _open_db() -> sqlite3.Connection:
    return get_db_connection(current_app.config.get("DATABASE_PATH"))


def login_required(view: Callable[..., Any]) -> Callable[..., Any]:
    """Ensure the request has a valid logged-in user and attach it to flask.g."""

    @wraps(view)
    def wrapped(*args: Any, **kwargs: Any) -> Any:
        user_id = session.get("user_id")
        if not user_id:
            return jsonify({"error": "Authentication required. Please log in."}), 401

        conn = _open_db()
        try:
            user = get_user_by_id(conn, int(user_id))
        finally:
            conn.close()

        if user is None:
            session.clear()
            return jsonify({"error": "Session expired. Please log in again."}), 401

        g.user_id = user["id"]
        g.user_email = user["email"]
        return view(*args, **kwargs)

    return wrapped


@auth_bp.post("/register")
def register() -> Any:
    try:
        email, password = validate_auth_payload(
            request.get_json(silent=True), is_register=True
        )
    except ValidationError as exc:
        return jsonify({"error": exc.message}), exc.status_code

    conn = _open_db()
    try:
        if get_user_by_email(conn, email) is not None:
            return jsonify({"error": "An account with this email already exists."}), 409

        password_hash = generate_password_hash(password)
        user = create_user(conn, email, password_hash)
    except sqlite3.IntegrityError:
        return jsonify({"error": "An account with this email already exists."}), 409
    finally:
        conn.close()

    session.clear()
    session["user_id"] = user["id"]
    session["email"] = user["email"]

    return jsonify({"message": "Account created successfully.", "user": user}), 201


@auth_bp.post("/login")
def login() -> Any:
    try:
        email, password = validate_auth_payload(
            request.get_json(silent=True), is_register=False
        )
    except ValidationError as exc:
        return jsonify({"error": exc.message}), exc.status_code

    conn = _open_db()
    try:
        user = get_user_by_email(conn, email)
    finally:
        conn.close()

    if user is None or not check_password_hash(user["password_hash"], password):
        return jsonify({"error": "Invalid email or password."}), 401

    session.clear()
    session["user_id"] = user["id"]
    session["email"] = user["email"]

    return jsonify(
        {
            "message": "Logged in successfully.",
            "user": {
                "id": user["id"],
                "email": user["email"],
                "created_at": user["created_at"],
            },
        }
    ), 200


@auth_bp.post("/logout")
def logout() -> Any:
    session.clear()
    return jsonify({"message": "Logged out successfully."}), 200


@auth_bp.get("/me")
def me() -> Any:
    user_id = session.get("user_id")
    if not user_id:
        return jsonify({"authenticated": False, "user": None}), 200

    conn = _open_db()
    try:
        user = get_user_by_id(conn, int(user_id))
    finally:
        conn.close()

    if user is None:
        session.clear()
        return jsonify({"authenticated": False, "user": None}), 200

    return jsonify(
        {
            "authenticated": True,
            "user": {
                "id": user["id"],
                "email": user["email"],
                "created_at": user["created_at"],
            },
        }
    ), 200