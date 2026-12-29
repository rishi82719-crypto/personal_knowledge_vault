from __future__ import annotations

import math
import re
import sqlite3
from typing import Any

from backend.app.models.note import get_tags_for_note, get_tags_map_for_notes
from backend.app.schemas.note import serialize_note

STOPWORDS = {
    "about", "after", "again", "against", "always", "before", "being", "between",
    "could", "every", "first", "from", "have", "into", "just", "keep", "more",
    "most", "never", "note", "notes", "only", "other", "over", "same", "should",
    "some", "such", "than", "that", "their", "them", "then", "there", "these",
    "they", "this", "those", "through", "under", "very", "want", "what", "when",
    "where", "which", "while", "with", "would", "your",
}

WORD_REGEX = re.compile(r"[a-z0-9]{4,}")


def _escape_like(value: str) -> str:
    """Escape SQLite LIKE wildcards so user input is matched literally."""
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _extract_keywords(title: str, body: str) -> set[str]:
    tokens = WORD_REGEX.findall(f"{title} {body}".lower())
    return {word for word in tokens if word not in STOPWORDS}


def search_notes(
    conn: sqlite3.Connection,
    user_id: int,
    filters: dict[str, Any],
) -> dict[str, Any]:
    """Query, filter, and paginate notes strictly scoped to user_id."""
    where_clauses: list[str] = ["n.user_id = ?"]
    params: list[Any] = [user_id]

    archived = filters.get("archived")
    if archived is not None:
        where_clauses.append("n.is_archived = ?")
        params.append(archived)

    bookmarked = filters.get("bookmarked")
    if bookmarked is not None:
        where_clauses.append("n.is_bookmarked = ?")
        params.append(bookmarked)

    pinned = filters.get("pinned")
    if pinned is not None:
        where_clauses.append("n.is_pinned = ?")
        params.append(pinned)

    category = filters.get("category")
    if category:
        where_clauses.append("LOWER(n.category) = LOWER(?)")
        params.append(category)

    date_from = filters.get("date_from")
    if date_from:
        where_clauses.append("DATE(n.updated_at) >= ?")
        params.append(date_from)

    date_to = filters.get("date_to")
    if date_to:
        where_clauses.append("DATE(n.updated_at) <= ?")
        params.append(date_to)

    q = filters.get("q")
    if q:
        pattern = f"%{_escape_like(q.lower())}%"
        where_clauses.append(
            "(LOWER(n.title) LIKE ? ESCAPE '\\' OR LOWER(n.body) LIKE ? ESCAPE '\\')"
        )
        params.extend([pattern, pattern])

    tag = filters.get("tag")
    if tag:
        where_clauses.append(
            """
            EXISTS (
                SELECT 1
                FROM note_tags nt
                INNER JOIN tags t ON t.id = nt.tag_id
                WHERE nt.note_id = n.id
                  AND t.user_id = ?
                  AND t.name = ?
            )
            """
        )
        params.extend([user_id, tag.lower()])

    where_sql = " AND ".join(where_clauses)

    total = conn.execute(
        f"SELECT COUNT(*) FROM notes n WHERE {where_sql}",
        tuple(params),
    ).fetchone()[0]

    page = filters["page"]
    limit = filters["limit"]
    offset = (page - 1) * limit
    total_pages = max(1, math.ceil(total / limit)) if total > 0 else 1

    rows = conn.execute(
        f"""
        SELECT n.*
        FROM notes n
        WHERE {where_sql}
        ORDER BY n.is_pinned DESC, n.updated_at DESC, n.id DESC
        LIMIT ? OFFSET ?
        """,
        tuple(params + [limit, offset]),
    ).fetchall()

    note_ids = [row["id"] for row in rows]
    tags_map = get_tags_map_for_notes(conn, note_ids)
    notes = [serialize_note(row, tags_map.get(row["id"], [])) for row in rows]

    return {
        "notes": notes,
        "pagination": {
            "page": page,
            "limit": limit,
            "total": total,
            "total_pages": total_pages,
            "has_next": page < total_pages,
            "has_prev": page > 1,
        },
    }


def find_related_notes(
    conn: sqlite3.Connection,
    user_id: int,
    note_id: int,
    *,
    limit: int = 4,
) -> list[dict[str, Any]]:
    """Find related active notes for the same user using shared tags and keyword overlap."""
    target = conn.execute(
        "SELECT * FROM notes WHERE id = ? AND user_id = ?",
        (note_id, user_id),
    ).fetchone()
    if target is None:
        return []

    target_tags = set(get_tags_for_note(conn, note_id))
    target_keywords = _extract_keywords(target["title"], target["body"])

    candidates = conn.execute(
        """
        SELECT * FROM notes
        WHERE user_id = ? AND id != ? AND is_archived = 0
        ORDER BY updated_at DESC
        """,
        (user_id, note_id),
    ).fetchall()

    if not candidates:
        return []

    candidate_ids = [row["id"] for row in candidates]
    tags_map = get_tags_map_for_notes(conn, candidate_ids)

    scored: list[tuple[int, str, dict[str, Any]]] = []
    for row in candidates:
        cand_tags = set(tags_map.get(row["id"], []))
        shared_tags = sorted(target_tags & cand_tags)
        cand_keywords = _extract_keywords(row["title"], row["body"])
        shared_keywords = sorted(target_keywords & cand_keywords)

        score = (len(shared_tags) * 3) + len(shared_keywords)
        if score <= 0:
            continue

        scored.append(
            (
                score,
                row["updated_at"],
                {
                    "id": row["id"],
                    "title": row["title"],
                    "category": row["category"],
                    "tags": sorted(cand_tags),
                    "shared_tags": shared_tags,
                    "shared_keywords": shared_keywords[:5],
                    "score": score,
                },
            )
        )

    scored.sort(key=lambda item: (item[0], item[1]), reverse=True)
    return [item[2] for item in scored[:limit]]