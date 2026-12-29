import os
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from werkzeug.security import generate_password_hash

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SCHEMA_PATH = PROJECT_ROOT / "database" / "schema.sql"
DEFAULT_DB_PATH = PROJECT_ROOT / "database" / "vault.db"


def get_db_path(db_path: str | Path | None = None) -> Path:
    """Resolve the active SQLite database file path."""
    if db_path is not None:
        return Path(db_path)
    env_path = os.getenv("DATABASE_PATH")
    if env_path:
        return Path(env_path)
    return DEFAULT_DB_PATH


def get_db_connection(db_path: str | Path | None = None) -> sqlite3.Connection:
    """Open a SQLite connection with dictionary-like rows and foreign keys enabled."""
    resolved_path = get_db_path(db_path)
    resolved_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(resolved_path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db(db_path: str | Path | None = None, seed: bool = True) -> None:
    """Initialize database tables from schema.sql and optionally seed starter data."""
    conn = get_db_connection(db_path)
    try:
        schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")
        conn.executescript(schema_sql)
        if seed:
            seed_database(conn)
        conn.commit()
    finally:
        conn.close()


def _timestamp_days_ago(days: int) -> str:
    dt = datetime.now(timezone.utc) - timedelta(days=days)
    return dt.strftime("%Y-%m-%d %H:%M:%S")


SEED_USERS = [
    ("alice@vault.local", "password123"),
    ("bob@vault.local", "password123"),
]

# 30 starter notes (18 for Alice, 12 for Bob) with overlapping tags and keywords
SEED_NOTES = [
    # --- Alice's 18 notes ---
    {
        "email": "alice@vault.local",
        "title": "Python Virtual Environments Checklist",
        "body": "Always isolate project dependencies with venv before installing Flask or pytest. Freeze requirements cleanly for team builds.",
        "category": "Engineering",
        "is_archived": 0,
        "is_pinned": 1,
        "is_bookmarked": 0,
        "days_ago": 1,
        "tags": ["python", "backend", "devops"],
    },
    {
        "email": "alice@vault.local",
        "title": "SQL Indexing Basics",
        "body": "Composite indexes on (user_id, updated_at) speed up per-user note listings and pagination queries in SQLite and PostgreSQL.",
        "category": "Engineering",
        "is_archived": 0,
        "is_pinned": 0,
        "is_bookmarked": 1,
        "days_ago": 2,
        "tags": ["sql", "backend", "study"],
    },
    {
        "email": "alice@vault.local",
        "title": "Flask Blueprint Architecture",
        "body": "Split routes into auth, notes, and tags blueprints so the backend architecture stays modular and easy to test.",
        "category": "Engineering",
        "is_archived": 0,
        "is_pinned": 1,
        "is_bookmarked": 1,
        "days_ago": 3,
        "tags": ["python", "backend", "architecture"],
    },
    {
        "email": "alice@vault.local",
        "title": "REST API Security Guidelines",
        "body": "Derive user ownership strictly from the authenticated session, never trust client-supplied user IDs, and validate every payload.",
        "category": "Security",
        "is_archived": 0,
        "is_pinned": 0,
        "is_bookmarked": 0,
        "days_ago": 4,
        "tags": ["security", "backend", "work"],
    },
    {
        "email": "alice@vault.local",
        "title": "Password Hashing with Werkzeug",
        "body": "Store salted password hashes using generate_password_hash and verify logins with check_password_hash. Never store plaintext secrets.",
        "category": "Security",
        "is_archived": 0,
        "is_pinned": 0,
        "is_bookmarked": 0,
        "days_ago": 5,
        "tags": ["security", "python"],
    },
    {
        "email": "alice@vault.local",
        "title": "Weekly Sprint Planning Notes",
        "body": "Focus this sprint on note creation, tag filtering, search accuracy, and automated pytest coverage before adding stretch exports.",
        "category": "Work",
        "is_archived": 0,
        "is_pinned": 0,
        "is_bookmarked": 0,
        "days_ago": 6,
        "tags": ["work", "planning"],
    },
    {
        "email": "alice@vault.local",
        "title": "Database Backup Strategy",
        "body": "Schedule nightly SQLite backups and verify restore scripts weekly so personal knowledge data always survives restarts or crashes.",
        "category": "Operations",
        "is_archived": 0,
        "is_pinned": 0,
        "is_bookmarked": 0,
        "days_ago": 7,
        "tags": ["sql", "devops", "work"],
    },
    {
        "email": "alice@vault.local",
        "title": "Full-Text Search Design Ideas",
        "body": "Start with case-insensitive LIKE search across title and body, then upgrade to SQLite FTS5 or PostgreSQL full-text search for ranking.",
        "category": "Ideas",
        "is_archived": 0,
        "is_pinned": 0,
        "is_bookmarked": 0,
        "days_ago": 8,
        "tags": ["sql", "ideas", "architecture"],
    },
    {
        "email": "alice@vault.local",
        "title": "CSS Grid Layout Snippets",
        "body": "Use a three-column responsive grid for sidebar navigation, note list cards, and the active note editor pane.",
        "category": "Frontend",
        "is_archived": 0,
        "is_pinned": 0,
        "is_bookmarked": 0,
        "days_ago": 9,
        "tags": ["frontend", "study"],
    },
    {
        "email": "alice@vault.local",
        "title": "JavaScript Fetch Error Handling",
        "body": "Always check response.ok after fetch() calls and parse JSON error messages to display helpful validation alerts to users.",
        "category": "Frontend",
        "is_archived": 0,
        "is_pinned": 0,
        "is_bookmarked": 0,
        "days_ago": 10,
        "tags": ["frontend", "study"],
    },
    {
        "email": "alice@vault.local",
        "title": "Reading List: Designing Data-Intensive Applications",
        "body": "Key takeaways on storage engines, B-tree indexing, replication lag, and schema evolution for resilient database systems.",
        "category": "Reading",
        "is_archived": 0,
        "is_pinned": 0,
        "is_bookmarked": 1,
        "days_ago": 12,
        "tags": ["books", "architecture", "sql"],
    },
    {
        "email": "alice@vault.local",
        "title": "Tagging System Schema Patterns",
        "body": "Use a dedicated tags table with a unique constraint on (user_id, name) plus a note_tags join table to prevent duplicate tags.",
        "category": "Engineering",
        "is_archived": 0,
        "is_pinned": 0,
        "is_bookmarked": 0,
        "days_ago": 13,
        "tags": ["sql", "ideas", "backend"],
    },
    {
        "email": "alice@vault.local",
        "title": "Keyboard Shortcuts for VS Code",
        "body": "Quick file jump with Ctrl+P, command palette with Ctrl+Shift+P, and multi-cursor editing with Ctrl+D speed up daily coding.",
        "category": "Productivity",
        "is_archived": 0,
        "is_pinned": 0,
        "is_bookmarked": 0,
        "days_ago": 14,
        "tags": ["work", "productivity"],
    },
    {
        "email": "alice@vault.local",
        "title": "Automated Testing with Pytest",
        "body": "Create an isolated temporary database fixture for each test run so create, search, tag filter, and ownership tests remain repeatable.",
        "category": "Engineering",
        "is_archived": 0,
        "is_pinned": 0,
        "is_bookmarked": 0,
        "days_ago": 15,
        "tags": ["python", "work", "devops"],
    },
    {
        "email": "alice@vault.local",
        "title": "Debugging SQLite Foreign Keys",
        "body": "Remember that SQLite disables foreign key enforcement by default on every new connection unless PRAGMA foreign_keys = ON is executed.",
        "category": "Engineering",
        "is_archived": 0,
        "is_pinned": 0,
        "is_bookmarked": 0,
        "days_ago": 17,
        "tags": ["sql", "python"],
    },
    {
        "email": "alice@vault.local",
        "title": "Old Meeting Notes: Q1 Kickoff",
        "body": "Reviewed milestones, team roles, and initial database schema drafts. Archived after Q1 deliverables wrapped up.",
        "category": "Work",
        "is_archived": 1,
        "is_pinned": 0,
        "is_bookmarked": 0,
        "days_ago": 20,
        "tags": ["work", "planning"],
    },
    {
        "email": "alice@vault.local",
        "title": "Deprecated Deployment Checklist",
        "body": "Legacy manual upload checklist kept in archive for reference before switching to automated environment configuration.",
        "category": "Operations",
        "is_archived": 1,
        "is_pinned": 0,
        "is_bookmarked": 0,
        "days_ago": 22,
        "tags": ["devops", "work"],
    },
    {
        "email": "alice@vault.local",
        "title": "Markdown Export Formatting Rules",
        "body": "Export each note with an H1 title, metadata header for category and tags, and clean horizontal rules between entries.",
        "category": "Ideas",
        "is_archived": 0,
        "is_pinned": 0,
        "is_bookmarked": 0,
        "days_ago": 24,
        "tags": ["ideas", "frontend", "python"],
    },
    # --- Bob's 12 notes ---
    {
        "email": "bob@vault.local",
        "title": "Bob's Private Database Credentials Audit",
        "body": "Rotate local database passwords every quarter and keep sensitive audit logs strictly private to Bob's account.",
        "category": "Security",
        "is_archived": 0,
        "is_pinned": 1,
        "is_bookmarked": 0,
        "days_ago": 1,
        "tags": ["sql", "security", "work"],
    },
    {
        "email": "bob@vault.local",
        "title": "Python Async Patterns",
        "body": "Compare asyncio task groups with standard synchronous Flask handlers when building small local APIs.",
        "category": "Engineering",
        "is_archived": 0,
        "is_pinned": 0,
        "is_bookmarked": 0,
        "days_ago": 3,
        "tags": ["python", "backend", "study"],
    },
    {
        "email": "bob@vault.local",
        "title": "Secret Project Roadmap",
        "body": "Confidential roadmap for Q2 feature launches, including soft delete trash recovery and keyword overlap suggestions.",
        "category": "Work",
        "is_archived": 0,
        "is_pinned": 0,
        "is_bookmarked": 1,
        "days_ago": 4,
        "tags": ["work", "planning", "ideas"],
    },
    {
        "email": "bob@vault.local",
        "title": "SQL Query Optimization Tips",
        "body": "Inspect EXPLAIN QUERY PLAN outputs to ensure tag filtering and date range queries use indexes rather than full table scans.",
        "category": "Engineering",
        "is_archived": 0,
        "is_pinned": 0,
        "is_bookmarked": 0,
        "days_ago": 6,
        "tags": ["sql", "backend"],
    },
    {
        "email": "bob@vault.local",
        "title": "Frontend Accessibility Checklist",
        "body": "Ensure every form input has a visible label, buttons support keyboard focus, and contrast ratios remain legible.",
        "category": "Frontend",
        "is_archived": 0,
        "is_pinned": 0,
        "is_bookmarked": 0,
        "days_ago": 8,
        "tags": ["frontend", "work"],
    },
    {
        "email": "bob@vault.local",
        "title": "Password Manager Migration",
        "body": "Audit reused credentials across dev tools, enable two-factor authentication, and store recovery codes offline.",
        "category": "Security",
        "is_archived": 0,
        "is_pinned": 0,
        "is_bookmarked": 0,
        "days_ago": 10,
        "tags": ["security", "productivity"],
    },
    {
        "email": "bob@vault.local",
        "title": "Backup Server Maintenance Log",
        "body": "Verified nightly database backup checksums and pruned snapshots older than thirty days to reclaim disk space.",
        "category": "Operations",
        "is_archived": 0,
        "is_pinned": 0,
        "is_bookmarked": 0,
        "days_ago": 12,
        "tags": ["devops", "work"],
    },
    {
        "email": "bob@vault.local",
        "title": "Book Notes: Clean Architecture",
        "body": "Keep business logic independent from web frameworks so models and search services can be tested cleanly.",
        "category": "Reading",
        "is_archived": 0,
        "is_pinned": 0,
        "is_bookmarked": 1,
        "days_ago": 14,
        "tags": ["books", "architecture"],
    },
    {
        "email": "bob@vault.local",
        "title": "Flask Error Handling Patterns",
        "body": "Return consistent JSON error payloads with proper HTTP status codes like 400 for validation issues and 404 for missing notes.",
        "category": "Engineering",
        "is_archived": 0,
        "is_pinned": 0,
        "is_bookmarked": 0,
        "days_ago": 16,
        "tags": ["python", "backend"],
    },
    {
        "email": "bob@vault.local",
        "title": "Search Ranking Brainstorm",
        "body": "Prioritize title matches above body matches and surface pinned notes at the top of search results.",
        "category": "Ideas",
        "is_archived": 0,
        "is_pinned": 0,
        "is_bookmarked": 0,
        "days_ago": 18,
        "tags": ["ideas", "architecture"],
    },
    {
        "email": "bob@vault.local",
        "title": "Archived Tax Receipts Reminder",
        "body": "All contractor invoices and software receipts filed away for the fiscal year.",
        "category": "Work",
        "is_archived": 1,
        "is_pinned": 0,
        "is_bookmarked": 0,
        "days_ago": 21,
        "tags": ["work", "planning"],
    },
    {
        "email": "bob@vault.local",
        "title": "Study Plan for System Design",
        "body": "Review caching layers, database partitioning, search indexing, and API pagination techniques over the next four weeks.",
        "category": "Reading",
        "is_archived": 0,
        "is_pinned": 0,
        "is_bookmarked": 0,
        "days_ago": 23,
        "tags": ["study", "architecture", "sql"],
    },
]


def seed_database(conn: sqlite3.Connection) -> None:
    """Populate starter users, notes, and tags if the database has no users yet."""
    existing_users = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    if existing_users > 0:
        return

    user_ids: dict[str, int] = {}
    for email, raw_password in SEED_USERS:
        password_hash = generate_password_hash(raw_password)
        cursor = conn.execute(
            "INSERT INTO users (email, password_hash) VALUES (?, ?)",
            (email, password_hash),
        )
        user_ids[email] = cursor.lastrowid

    for item in SEED_NOTES:
        uid = user_ids[item["email"]]
        ts = _timestamp_days_ago(item["days_ago"])
        cursor = conn.execute(
            """
            INSERT INTO notes (
                user_id, title, body, category,
                is_archived, is_pinned, is_bookmarked,
                created_at, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                uid,
                item["title"],
                item["body"],
                item["category"],
                item["is_archived"],
                item["is_pinned"],
                item["is_bookmarked"],
                ts,
                ts,
            ),
        )
        note_id = cursor.lastrowid

        for raw_tag in item["tags"]:
            tag_name = raw_tag.strip().lower()
            conn.execute(
                "INSERT OR IGNORE INTO tags (user_id, name) VALUES (?, ?)",
                (uid, tag_name),
            )
            tag_row = conn.execute(
                "SELECT id FROM tags WHERE user_id = ? AND name = ?",
                (uid, tag_name),
            ).fetchone()
            conn.execute(
                "INSERT OR IGNORE INTO note_tags (note_id, tag_id) VALUES (?, ?)",
                (note_id, tag_row["id"]),
            )