from __future__ import annotations

import sqlite3
from typing import Any

from backend.app.schemas.note import serialize_note

ALLOWED_UPDATE_FIELDS = (
    "title",
    "body",
    "category",
    "is_archived",
    "is_pinned",
    "is_bookmarked",
)


# ---------------------------------------------------------------------------
# User Helpers
# ---------------------------------------------------------------------------


def get_user_by_email(conn: sqlite3.Connection, email: str) -> sqlite3.Row | None:
    return conn.execute(
        "SELECT id, email, password_hash, created_at FROM users WHERE email = ?",
        (email.strip().lower(),),
    ).fetchone()


def get_user_by_id(conn: sqlite3.Connection, user_id: int) -> sqlite3.Row | None:
    return conn.execute(
        "SELECT id, email, created_at FROM users WHERE id = ?",
        (user_id,),
    ).fetchone()


def create_user(
    conn: sqlite3.Connection, email: str, password_hash: str
) -> dict[str, Any]:
    cursor = conn.execute(
        "INSERT INTO users (email, password_hash) VALUES (?, ?)",
        (email.strip().lower(), password_hash),
    )
    conn.commit()
    row = get_user_by_id(conn, cursor.lastrowid)
    return {
        "id": row["id"],
        "email": row["email"],
        "created_at": row["created_at"],
    }


# ---------------------------------------------------------------------------
# Tag & Category Helpers
# ---------------------------------------------------------------------------


def get_tags_for_note(conn: sqlite3.Connection, note_id: int) -> list[str]:
    rows = conn.execute(
        """
        SELECT t.name
        FROM tags t
        INNER JOIN note_tags nt ON nt.tag_id = t.id
        WHERE nt.note_id = ?
        ORDER BY t.name ASC
        """,
        (note_id,),
    ).fetchall()
    return [row["name"] for row in rows]


def get_tags_map_for_notes(
    conn: sqlite3.Connection, note_ids: list[int]
) -> dict[int, list[str]]:
    if not note_ids:
        return {}

    placeholders = ",".join("?" for _ in note_ids)
    rows = conn.execute(
        f"""
        SELECT nt.note_id, t.name
        FROM note_tags nt
        INNER JOIN tags t ON t.id = nt.tag_id
        WHERE nt.note_id IN ({placeholders})
        ORDER BY t.name ASC
        """,
        tuple(note_ids),
    ).fetchall()

    tags_map: dict[int, list[str]] = {nid: [] for nid in note_ids}
    for row in rows:
        tags_map[row["note_id"]].append(row["name"])
    return tags_map


def attach_tags_to_note(
    conn: sqlite3.Connection,
    user_id: int,
    note_id: int,
    tag_names: list[str],
    *,
    replace: bool = False,
) -> list[str] | None:
    """Attach unique tags to a note owned by user_id. Returns None if not owned."""
    owned = conn.execute(
        "SELECT id FROM notes WHERE id = ? AND user_id = ?",
        (note_id, user_id),
    ).fetchone()
    if owned is None:
        return None

    if replace:
        conn.execute("DELETE FROM note_tags WHERE note_id = ?", (note_id,))

    for raw_tag in tag_names:
        tag_name = raw_tag.strip().lower()
        if not tag_name:
            continue
        conn.execute(
            "INSERT OR IGNORE INTO tags (user_id, name) VALUES (?, ?)",
            (user_id, tag_name),
        )
        tag_row = conn.execute(
            "SELECT id FROM tags WHERE user_id = ? AND name = ?",
            (user_id, tag_name),
        ).fetchone()
        conn.execute(
            "INSERT OR IGNORE INTO note_tags (note_id, tag_id) VALUES (?, ?)",
            (note_id, tag_row["id"]),
        )

    conn.execute(
        "UPDATE notes SET updated_at = CURRENT_TIMESTAMP WHERE id = ? AND user_id = ?",
        (note_id, user_id),
    )
    conn.commit()
    return get_tags_for_note(conn, note_id)


def list_user_tags(conn: sqlite3.Connection, user_id: int) -> list[dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT
            t.id,
            t.name,
            COUNT(n.id) AS note_count
        FROM tags t
        LEFT JOIN note_tags nt ON nt.tag_id = t.id
        LEFT JOIN notes n ON n.id = nt.note_id AND n.user_id = t.user_id
        WHERE t.user_id = ?
        GROUP BY t.id, t.name
        ORDER BY t.name ASC
        """,
        (user_id,),
    ).fetchall()
    return [
        {"id": row["id"], "name": row["name"], "note_count": row["note_count"]}
        for row in rows
    ]


def list_user_categories(conn: sqlite3.Connection, user_id: int) -> list[dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT category AS name, COUNT(*) AS note_count
        FROM notes
        WHERE user_id = ?
        GROUP BY category
        ORDER BY category ASC
        """,
        (user_id,),
    ).fetchall()
    return [{"name": row["name"], "note_count": row["note_count"]} for row in rows]


# ---------------------------------------------------------------------------
# Note CRUD Helpers (All Strictly Scoped to user_id)
# ---------------------------------------------------------------------------


def create_note(
    conn: sqlite3.Connection, user_id: int, data: dict[str, Any]
) -> dict[str, Any]:
    cursor = conn.execute(
        """
        INSERT INTO notes (
            user_id, title, body, category,
            is_archived, is_pinned, is_bookmarked
        )
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            user_id,
            data["title"],
            data["body"],
            data["category"],
            data["is_archived"],
            data["is_pinned"],
            data["is_bookmarked"],
        ),
    )
    note_id = cursor.lastrowid

    for tag_name in data.get("tags", []):
        conn.execute(
            "INSERT OR IGNORE INTO tags (user_id, name) VALUES (?, ?)",
            (user_id, tag_name),
        )
        tag_row = conn.execute(
            "SELECT id FROM tags WHERE user_id = ? AND name = ?",
            (user_id, tag_name),
        ).fetchone()
        conn.execute(
            "INSERT OR IGNORE INTO note_tags (note_id, tag_id) VALUES (?, ?)",
            (note_id, tag_row["id"]),
        )

    conn.commit()
    return get_note_by_id(conn, user_id, note_id)  # type: ignore[return-value]


def get_note_by_id(
    conn: sqlite3.Connection, user_id: int, note_id: int
) -> dict[str, Any] | None:
    row = conn.execute(
        "SELECT * FROM notes WHERE id = ? AND user_id = ?",
        (note_id, user_id),
    ).fetchone()
    if row is None:
        return None
    tags = get_tags_for_note(conn, note_id)
    return serialize_note(row, tags)


def update_note(
    conn: sqlite3.Connection,
    user_id: int,
    note_id: int,
    updates: dict[str, Any],
) -> dict[str, Any] | None:
    existing = conn.execute(
        "SELECT id FROM notes WHERE id = ? AND user_id = ?",
        (note_id, user_id),
    ).fetchone()
    if existing is None:
        return None

    set_clauses: list[str] = []
    params: list[Any] = []

    for field in ALLOWED_UPDATE_FIELDS:
        if field in updates:
            set_clauses.append(f"{field} = ?")
            params.append(updates[field])

    if set_clauses:
        set_clauses.append("updated_at = CURRENT_TIMESTAMP")
        params.extend([note_id, user_id])
        conn.execute(
            f"UPDATE notes SET {', '.join(set_clauses)} WHERE id = ? AND user_id = ?",
            tuple(params),
        )
        conn.commit()

    if "tags" in updates:
        attach_tags_to_note(conn, user_id, note_id, updates["tags"], replace=True)

    return get_note_by_id(conn, user_id, note_id)


def delete_note(conn: sqlite3.Connection, user_id: int, note_id: int) -> bool:
    """Permanently delete a note owned by user_id."""
    cursor = conn.execute(
        "DELETE FROM notes WHERE id = ? AND user_id = ?",
        (note_id, user_id),
    )
    conn.commit()
    return cursor.rowcount > 0


def get_all_notes_for_export(
    conn: sqlite3.Connection,
    user_id: int,
    *,
    include_archived: bool = True,
) -> list[dict[str, Any]]:
    if include_archived:
        rows = conn.execute(
            """
            SELECT * FROM notes
            WHERE user_id = ?
            ORDER BY is_pinned DESC, updated_at DESC, id DESC
            """,
            (user_id,),
        ).fetchall()
    else:
        rows = conn.execute(
            """
            SELECT * FROM notes
            WHERE user_id = ? AND is_archived = 0
            ORDER BY is_pinned DESC, updated_at DESC, id DESC
            """,
            (user_id,),
        ).fetchall()

    note_ids = [row["id"] for row in rows]
    tags_map = get_tags_map_for_notes(conn, note_ids)
    return [serialize_note(row, tags_map.get(row["id"], [])) for row in rows]