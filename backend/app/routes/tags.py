from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from typing import Any

from flask import Blueprint, Response, current_app, g, jsonify, request

from backend.app.database import get_db_connection
from backend.app.models.note import (
    get_all_notes_for_export,
    list_user_categories,
    list_user_tags,
)
from backend.app.routes.auth import login_required

tags_bp = Blueprint("tags", __name__, url_prefix="/api")


def _open_db() -> sqlite3.Connection:
    return get_db_connection(current_app.config.get("DATABASE_PATH"))


def _render_markdown_export(user_email: str, notes: list[dict[str, Any]]) -> str:
    """Format a user's notes as a clean, readable Markdown document."""
    exported_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    lines = [
        "# Personal Knowledge Vault Export",
        "",
        f"- **Account:** {user_email}",
        f"- **Exported At:** {exported_at}",
        f"- **Total Notes:** {len(notes)}",
        "",
        "---",
        "",
    ]

    if not notes:
        lines.append("_No notes available to export._")
        return "\n".join(lines)

    for note in notes:
        tags_text = ", ".join(f"`#{t}`" for t in note["tags"]) if note["tags"] else "_None_"
        flags: list[str] = []
        if note["is_pinned"]:
            flags.append("Pinned")
        if note["is_bookmarked"]:
            flags.append("Bookmarked")
        if note["is_archived"]:
            flags.append("Archived")
        status_text = ", ".join(flags) if flags else "Active"

        lines.extend(
            [
                f"## {note['title']}",
                "",
                f"- **Category:** {note['category']}",
                f"- **Tags:** {tags_text}",
                f"- **Status:** {status_text}",
                f"- **Updated:** {note['updated_at']}",
                "",
                note["body"] if note["body"] else "_No content._",
                "",
                "---",
                "",
            ]
        )

    return "\n".join(lines)


@tags_bp.get("/tags")
@login_required
def get_tags() -> Any:
    conn = _open_db()
    try:
        tags = list_user_tags(conn, g.user_id)
    finally:
        conn.close()
    return jsonify({"tags": tags}), 200


@tags_bp.get("/categories")
@login_required
def get_categories() -> Any:
    conn = _open_db()
    try:
        categories = list_user_categories(conn, g.user_id)
    finally:
        conn.close()
    return jsonify({"categories": categories}), 200


@tags_bp.get("/export")
@login_required
def export_notes() -> Any:
    export_format = (request.args.get("format") or "json").strip().lower()
    if export_format not in ("json", "md"):
        return jsonify(
            {"error": "Invalid export format. Supported formats are 'json' and 'md'."}
        ), 400

    include_archived_raw = (request.args.get("include_archived") or "true").strip().lower()
    include_archived = include_archived_raw not in ("false", "0", "no")

    conn = _open_db()
    try:
        notes = get_all_notes_for_export(
            conn, g.user_id, include_archived=include_archived
        )
    finally:
        conn.close()

    if export_format == "md":
        markdown_content = _render_markdown_export(g.user_email, notes)
        return Response(
            markdown_content,
            status=200,
            mimetype="text/markdown; charset=utf-8",
            headers={
                "Content-Disposition": 'attachment; filename="knowledge-vault-notes.md"'
            },
        )

    payload = {
        "account": g.user_email,
        "exported_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "total_notes": len(notes),
        "notes": notes,
    }
    return Response(
        json.dumps(payload, indent=2),
        status=200,
        mimetype="application/json",
        headers={
            "Content-Disposition": 'attachment; filename="knowledge-vault-notes.json"'
        },
    )