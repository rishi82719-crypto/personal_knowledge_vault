from __future__ import annotations

import sqlite3
from typing import Any

from flask import Blueprint, current_app, g, jsonify, request

from backend.app.database import get_db_connection
from backend.app.models.note import (
    attach_tags_to_note,
    create_note,
    delete_note,
    get_note_by_id,
    update_note,
)
from backend.app.routes.auth import login_required
from backend.app.schemas.note import (
    ValidationError,
    normalize_tags,
    validate_list_params,
    validate_note_create,
    validate_note_update,
)
from backend.app.services.search import find_related_notes, search_notes

notes_bp = Blueprint("notes", __name__, url_prefix="/api/notes")


def _open_db() -> sqlite3.Connection:
    return get_db_connection(current_app.config.get("DATABASE_PATH"))


def _parse_note_id(raw_id: str) -> int:
    """Validate that a route note ID is a positive integer."""
    try:
        note_id = int(raw_id)
    except (TypeError, ValueError) as exc:
        raise ValidationError("Invalid note ID. Must be a positive integer.") from exc
    if note_id < 1:
        raise ValidationError("Invalid note ID. Must be a positive integer.")
    return note_id


@notes_bp.get("")
@login_required
def list_notes() -> Any:
    try:
        filters = validate_list_params(request.args)
    except ValidationError as exc:
        return jsonify({"error": exc.message}), exc.status_code

    conn = _open_db()
    try:
        result = search_notes(conn, g.user_id, filters)
    finally:
        conn.close()

    return jsonify(result), 200


@notes_bp.post("")
@login_required
def create_note_route() -> Any:
    try:
        data = validate_note_create(request.get_json(silent=True))
    except ValidationError as exc:
        return jsonify({"error": exc.message}), exc.status_code

    conn = _open_db()
    try:
        note = create_note(conn, g.user_id, data)
    finally:
        conn.close()

    return jsonify({"message": "Note created successfully.", "note": note}), 201


@notes_bp.get("/<raw_id>")
@login_required
def get_note_route(raw_id: str) -> Any:
    try:
        note_id = _parse_note_id(raw_id)
    except ValidationError as exc:
        return jsonify({"error": exc.message}), exc.status_code

    conn = _open_db()
    try:
        note = get_note_by_id(conn, g.user_id, note_id)
        if note is None:
            return jsonify({"error": "Note not found."}), 404
        related = find_related_notes(conn, g.user_id, note_id)
    finally:
        conn.close()

    return jsonify({"note": note, "related": related}), 200


@notes_bp.patch("/<raw_id>")
@login_required
def update_note_route(raw_id: str) -> Any:
    try:
        note_id = _parse_note_id(raw_id)
        updates = validate_note_update(request.get_json(silent=True))
    except ValidationError as exc:
        return jsonify({"error": exc.message}), exc.status_code

    conn = _open_db()
    try:
        note = update_note(conn, g.user_id, note_id, updates)
    finally:
        conn.close()

    if note is None:
        return jsonify({"error": "Note not found."}), 404

    return jsonify({"message": "Note updated successfully.", "note": note}), 200


@notes_bp.delete("/<raw_id>")
@login_required
def delete_note_route(raw_id: str) -> Any:
    try:
        note_id = _parse_note_id(raw_id)
    except ValidationError as exc:
        return jsonify({"error": exc.message}), exc.status_code

    conn = _open_db()
    try:
        deleted = delete_note(conn, g.user_id, note_id)
    finally:
        conn.close()

    if not deleted:
        return jsonify({"error": "Note not found."}), 404

    return jsonify({"message": "Note permanently deleted.", "id": note_id}), 200


@notes_bp.post("/<raw_id>/tags")
@login_required
def add_note_tags_route(raw_id: str) -> Any:
    try:
        note_id = _parse_note_id(raw_id)
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict):
            raise ValidationError("Request body must be a valid JSON object.")

        if "tags" in payload:
            raw_tags = payload["tags"]
        elif "tag" in payload:
            raw_tags = [payload["tag"]]
        else:
            raise ValidationError("Provide 'tags' (list) or 'tag' (string).")

        tags = normalize_tags(raw_tags)
        replace = bool(payload.get("replace", False))
        if not tags and not replace:
            raise ValidationError("Provide at least one non-empty tag.")
    except ValidationError as exc:
        return jsonify({"error": exc.message}), exc.status_code

    conn = _open_db()
    try:
        updated_tags = attach_tags_to_note(
            conn, g.user_id, note_id, tags, replace=replace
        )
    finally:
        conn.close()

    if updated_tags is None:
        return jsonify({"error": "Note not found."}), 404

    return jsonify(
        {
            "message": "Tags updated successfully.",
            "note_id": note_id,
            "tags": updated_tags,
        }
    ), 200


@notes_bp.get("/<raw_id>/related")
@login_required
def related_notes_route(raw_id: str) -> Any:
    try:
        note_id = _parse_note_id(raw_id)
    except ValidationError as exc:
        return jsonify({"error": exc.message}), exc.status_code

    conn = _open_db()
    try:
        note = get_note_by_id(conn, g.user_id, note_id)
        if note is None:
            return jsonify({"error": "Note not found."}), 404
        related = find_related_notes(conn, g.user_id, note_id)
    finally:
        conn.close()

    return jsonify({"note_id": note_id, "related": related}), 200