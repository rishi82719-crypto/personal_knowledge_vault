from __future__ import annotations

import re
from datetime import datetime
from typing import Any

MAX_TITLE_LENGTH = 200
MAX_BODY_LENGTH = 50_000
MAX_CATEGORY_LENGTH = 60
MAX_TAG_LENGTH = 40
MAX_TAGS_PER_NOTE = 20
DEFAULT_PAGE_SIZE = 10
MAX_PAGE_SIZE = 50

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class ValidationError(ValueError):
    """Raised when request input fails validation rules."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _require_dict(data: Any) -> dict[str, Any]:
    if not isinstance(data, dict):
        raise ValidationError("Request body must be a valid JSON object.")
    return data


def _parse_bool(value: Any, field_name: str) -> int:
    if isinstance(value, bool):
        return 1 if value else 0
    if isinstance(value, int) and value in (0, 1):
        return value
    if isinstance(value, str):
        lowered = value.strip().lower()
        if lowered in ("true", "1", "yes"):
            return 1
        if lowered in ("false", "0", "no"):
            return 0
    raise ValidationError(f"Field '{field_name}' must be a boolean.")


def _validate_title(raw_title: Any) -> str:
    if not isinstance(raw_title, str):
        raise ValidationError("Title is required and must be text.")
    title = raw_title.strip()
    if not title:
        raise ValidationError("Title cannot be blank.")
    if len(title) > MAX_TITLE_LENGTH:
        raise ValidationError(
            f"Title exceeds maximum length of {MAX_TITLE_LENGTH} characters."
        )
    return title


def _validate_body(raw_body: Any) -> str:
    if raw_body is None:
        return ""
    if not isinstance(raw_body, str):
        raise ValidationError("Body must be text.")
    if len(raw_body) > MAX_BODY_LENGTH:
        raise ValidationError(
            f"Note body is too large (maximum {MAX_BODY_LENGTH} characters)."
        )
    return raw_body


def _validate_category(raw_category: Any) -> str:
    if raw_category is None:
        return "General"
    if not isinstance(raw_category, str):
        raise ValidationError("Category must be text.")
    category = raw_category.strip() or "General"
    if len(category) > MAX_CATEGORY_LENGTH:
        raise ValidationError(
            f"Category exceeds maximum length of {MAX_CATEGORY_LENGTH} characters."
        )
    return category


def normalize_tags(raw_tags: Any) -> list[str]:
    """Validate, clean, lowercase, and deduplicate a list or CSV string of tags."""
    if raw_tags is None:
        return []

    if isinstance(raw_tags, str):
        items = raw_tags.split(",")
    elif isinstance(raw_tags, list):
        items = raw_tags
    else:
        raise ValidationError("Tags must be a list of tag names.")

    cleaned: list[str] = []
    seen: set[str] = set()

    for item in items:
        if not isinstance(item, str):
            raise ValidationError("Each tag must be a text string.")
        tag = item.strip().lower()
        if not tag:
            continue
        if len(tag) > MAX_TAG_LENGTH:
            raise ValidationError(
                f"Tag '{tag[:20]}...' exceeds maximum length of {MAX_TAG_LENGTH} characters."
            )
        if tag not in seen:
            seen.add(tag)
            cleaned.append(tag)

    if len(cleaned) > MAX_TAGS_PER_NOTE:
        raise ValidationError(
            f"A note can have at most {MAX_TAGS_PER_NOTE} tags."
        )

    return cleaned


def validate_auth_payload(
    data: Any, *, is_register: bool = False
) -> tuple[str, str]:
    payload = _require_dict(data)
    raw_email = payload.get("email")
    raw_password = payload.get("password")

    if not isinstance(raw_email, str) or not EMAIL_REGEX.match(raw_email.strip()):
        raise ValidationError("Please provide a valid email address.")
    if not isinstance(raw_password, str) or not raw_password:
        raise ValidationError("Password is required.")
    if is_register and len(raw_password) < 6:
        raise ValidationError("Password must be at least 6 characters long.")

    return raw_email.strip().lower(), raw_password


def validate_note_create(data: Any) -> dict[str, Any]:
    payload = _require_dict(data)
    return {
        "title": _validate_title(payload.get("title")),
        "body": _validate_body(payload.get("body", "")),
        "category": _validate_category(payload.get("category")),
        "is_archived": _parse_bool(payload.get("is_archived", False), "is_archived"),
        "is_pinned": _parse_bool(payload.get("is_pinned", False), "is_pinned"),
        "is_bookmarked": _parse_bool(
            payload.get("is_bookmarked", False), "is_bookmarked"
        ),
        "tags": normalize_tags(payload.get("tags", [])),
    }


def validate_note_update(data: Any) -> dict[str, Any]:
    payload = _require_dict(data)
    updates: dict[str, Any] = {}

    if "title" in payload:
        updates["title"] = _validate_title(payload["title"])
    if "body" in payload:
        updates["body"] = _validate_body(payload["body"])
    if "category" in payload:
        updates["category"] = _validate_category(payload["category"])
    if "is_archived" in payload:
        updates["is_archived"] = _parse_bool(payload["is_archived"], "is_archived")
    if "is_pinned" in payload:
        updates["is_pinned"] = _parse_bool(payload["is_pinned"], "is_pinned")
    if "is_bookmarked" in payload:
        updates["is_bookmarked"] = _parse_bool(
            payload["is_bookmarked"], "is_bookmarked"
        )
    if "tags" in payload:
        updates["tags"] = normalize_tags(payload["tags"])

    if not updates:
        raise ValidationError("Provide at least one valid field to update.")

    return updates


def _parse_date_param(raw_value: str | None, field_name: str) -> str | None:
    if not raw_value:
        return None
    cleaned = raw_value.strip()
    try:
        datetime.strptime(cleaned, "%Y-%m-%d")
    except ValueError as exc:
        raise ValidationError(
            f"Query parameter '{field_name}' must use YYYY-MM-DD format."
        ) from exc
    return cleaned


def validate_list_params(args: Any) -> dict[str, Any]:
    q = (args.get("q") or "").strip()
    tag = (args.get("tag") or "").strip().lower()
    category = (args.get("category") or "").strip()

    archived_raw = (args.get("archived") or "false").strip().lower()
    if archived_raw in ("false", "0", "no", ""):
        archived: int | None = 0
    elif archived_raw in ("true", "1", "yes"):
        archived = 1
    elif archived_raw == "all":
        archived = None
    else:
        raise ValidationError("Query parameter 'archived' must be true, false, or all.")

    bookmarked_raw = (args.get("bookmarked") or "").strip().lower()
    bookmarked = _parse_bool(bookmarked_raw, "bookmarked") if bookmarked_raw else None

    pinned_raw = (args.get("pinned") or "").strip().lower()
    pinned = _parse_bool(pinned_raw, "pinned") if pinned_raw else None

    date_from = _parse_date_param(args.get("from"), "from")
    date_to = _parse_date_param(args.get("to"), "to")

    try:
        page = int(args.get("page", 1))
        limit = int(args.get("limit", DEFAULT_PAGE_SIZE))
    except (TypeError, ValueError) as exc:
        raise ValidationError("Parameters 'page' and 'limit' must be integers.") from exc

    if page < 1:
        raise ValidationError("Parameter 'page' must be at least 1.")
    if limit < 1 or limit > MAX_PAGE_SIZE:
        raise ValidationError(
            f"Parameter 'limit' must be between 1 and {MAX_PAGE_SIZE}."
        )

    return {
        "q": q,
        "tag": tag,
        "category": category,
        "archived": archived,
        "bookmarked": bookmarked,
        "pinned": pinned,
        "date_from": date_from,
        "date_to": date_to,
        "page": page,
        "limit": limit,
    }


def serialize_note(row: Any, tags: list[str] | None = None) -> dict[str, Any]:
    """Convert a SQLite note row and its tags into a JSON-ready dictionary."""
    return {
        "id": row["id"],
        "user_id": row["user_id"],
        "title": row["title"],
        "body": row["body"],
        "category": row["category"],
        "is_archived": bool(row["is_archived"]),
        "is_pinned": bool(row["is_pinned"]),
        "is_bookmarked": bool(row["is_bookmarked"]),
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
        "tags": sorted(tags) if tags is not None else [],
    }