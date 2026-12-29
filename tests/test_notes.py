from __future__ import annotations

import sys
from pathlib import Path

import pytest

# Ensure project root is importable regardless of where pytest is invoked
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.app.main import create_app
from backend.app.schemas.note import MAX_BODY_LENGTH


@pytest.fixture()
def db_file(tmp_path: Path) -> Path:
    """Provide an isolated SQLite database path for each test."""
    return tmp_path / "test_vault.db"


@pytest.fixture()
def app(db_file: Path):
    """Create a Flask test app seeded with Alice, Bob, and 30 starter notes."""
    application = create_app(
        {
            "TESTING": True,
            "DATABASE_PATH": str(db_file),
            "SEED_DB": True,
            "SECRET_KEY": "test-secret-key",
        }
    )
    return application


@pytest.fixture()
def client(app):
    return app.test_client()


def login_as(test_client, email: str, password: str = "password123") -> None:
    response = test_client.post(
        "/api/auth/login",
        json={"email": email, "password": password},
    )
    assert response.status_code == 200, f"Login failed for {email}: {response.get_json()}"


# ===========================================================================
# MINIMUM REQUIRED TEST CASES (Blueprint)
# ===========================================================================


def test_create_note_with_valid_data(client):
    """1. Create a note with valid data and verify it is persisted."""
    login_as(client, "alice@vault.local")

    response = client.post(
        "/api/notes",
        json={
            "title": "PostgreSQL Full-Text Search Notes",
            "body": "Use tsvector and GIN indexes for fast keyword ranking.",
            "category": "Engineering",
            "tags": ["sql", "search", "backend"],
        },
    )

    assert response.status_code == 201
    data = response.get_json()
    note = data["note"]
    assert note["title"] == "PostgreSQL Full-Text Search Notes"
    assert note["category"] == "Engineering"
    assert note["tags"] == ["backend", "search", "sql"]
    assert note["is_archived"] is False

    # Confirm the created note can be fetched back by ID
    fetch_res = client.get(f"/api/notes/{note['id']}")
    assert fetch_res.status_code == 200
    assert fetch_res.get_json()["note"]["title"] == "PostgreSQL Full-Text Search Notes"


def test_reject_blank_title(client):
    """2. Reject creating or updating a note with an empty or whitespace-only title."""
    login_as(client, "alice@vault.local")

    for bad_title in ("", "   ", "\n\t"):
        res = client.post(
            "/api/notes",
            json={"title": bad_title, "body": "Body without a valid title."},
        )
        assert res.status_code == 400
        assert "title" in res.get_json()["error"].lower()


def test_search_finds_phrase_in_note_body_without_leaking_other_users(client):
    """3. Search matches a phrase inside the note body and never returns another user's notes."""
    login_as(client, "alice@vault.local")

    # Phrase inside Alice's seeded note body ("SQL Indexing Basics")
    res = client.get("/api/notes?q=Composite+indexes+on")
    assert res.status_code == 200
    notes = res.get_json()["notes"]
    assert len(notes) == 1
    assert notes[0]["title"] == "SQL Indexing Basics"

    # Phrase that exists ONLY in Bob's seeded note ("Secret Project Roadmap")
    leak_check = client.get("/api/notes?q=Confidential+roadmap+for+Q2")
    assert leak_check.status_code == 200
    assert leak_check.get_json()["notes"] == []


def test_tag_filter_returns_only_matching_notes(client):
    """4. Tag filter returns exclusively notes attached to that tag for the logged-in user."""
    login_as(client, "alice@vault.local")

    res = client.get("/api/notes?tag=security")
    assert res.status_code == 200
    notes = res.get_json()["notes"]
    assert len(notes) >= 2
    for note in notes:
        assert "security" in note["tags"]


def test_user_cannot_read_edit_or_delete_another_users_note(app):
    """5. Ownership check prevents Bob from reading, editing, tagging, or deleting Alice's note."""
    alice_client = app.test_client()
    bob_client = app.test_client()

    login_as(alice_client, "alice@vault.local")
    create_res = alice_client.post(
        "/api/notes",
        json={"title": "Alice Top Secret Note", "body": "Private to Alice only."},
    )
    assert create_res.status_code == 201
    alice_note_id = create_res.get_json()["note"]["id"]

    login_as(bob_client, "bob@vault.local")

    assert bob_client.get(f"/api/notes/{alice_note_id}").status_code == 404
    assert (
        bob_client.patch(
            f"/api/notes/{alice_note_id}",
            json={"title": "Hacked by Bob"},
        ).status_code
        == 404
    )
    assert (
        bob_client.post(
            f"/api/notes/{alice_note_id}/tags",
            json={"tags": ["intrusion"]},
        ).status_code
        == 404
    )
    assert bob_client.delete(f"/api/notes/{alice_note_id}").status_code == 404

    # Verify Alice's note remains completely untouched
    verify_res = alice_client.get(f"/api/notes/{alice_note_id}")
    assert verify_res.status_code == 200
    assert verify_res.get_json()["note"]["title"] == "Alice Top Secret Note"


# ===========================================================================
# EXTRA EDGE-CASE & CHALLENGE TESTS
# ===========================================================================


def test_prevent_duplicate_tags_for_same_user(client):
    """Duplicate tags (including different casing/spacing) are deduplicated per user."""
    login_as(client, "alice@vault.local")

    create_res = client.post(
        "/api/notes",
        json={
            "title": "Duplicate Tag Guard",
            "body": "Testing tag uniqueness.",
            "tags": ["Python", "python", "  PYTHON ", "flask"],
        },
    )
    assert create_res.status_code == 201
    note = create_res.get_json()["note"]
    assert note["tags"] == ["flask", "python"]

    # Adding the same tag again via POST /api/notes/<id>/tags should not duplicate it
    tag_res = client.post(
        f"/api/notes/{note['id']}/tags",
        json={"tags": ["PYTHON", "Flask", "testing"]},
    )
    assert tag_res.status_code == 200
    assert tag_res.get_json()["tags"] == ["flask", "python", "testing"]

    # Verify the user's global tag list contains only one 'python' entry
    all_tags = client.get("/api/tags").get_json()["tags"]
    python_entries = [t for t in all_tags if t["name"] == "python"]
    assert len(python_entries) == 1


def test_reject_oversized_body_and_invalid_note_ids(client):
    """Reject bodies exceeding MAX_BODY_LENGTH and non-numeric or non-positive IDs."""
    login_as(client, "alice@vault.local")

    oversized_res = client.post(
        "/api/notes",
        json={"title": "Huge Note", "body": "x" * (MAX_BODY_LENGTH + 1)},
    )
    assert oversized_res.status_code == 400
    assert "too large" in oversized_res.get_json()["error"].lower()

    for bad_id in ("abc", "0", "-5"):
        assert client.get(f"/api/notes/{bad_id}").status_code == 400
        assert client.patch(f"/api/notes/{bad_id}", json={"title": "Valid"}).status_code == 400
        assert client.delete(f"/api/notes/{bad_id}").status_code == 400


def test_archive_with_patch_and_permanent_delete(client):
    """Archive uses PATCH and separates archived notes; DELETE removes the note permanently."""
    login_as(client, "alice@vault.local")

    created = client.post(
        "/api/notes",
        json={"title": "Temporary Sprint Checklist", "body": "Archive then delete me."},
    ).get_json()["note"]
    note_id = created["id"]

    # Archive via PATCH
    patch_res = client.patch(f"/api/notes/{note_id}", json={"is_archived": True})
    assert patch_res.status_code == 200
    assert patch_res.get_json()["note"]["is_archived"] is True

    # Excluded from default active list, visible when archived=true
    active_ids = [
        n["id"] for n in client.get("/api/notes?q=Temporary+Sprint+Checklist").get_json()["notes"]
    ]
    archived_ids = [
        n["id"]
        for n in client.get(
            "/api/notes?archived=true&q=Temporary+Sprint+Checklist"
        ).get_json()["notes"]
    ]
    assert note_id not in active_ids
    assert note_id in archived_ids

    # Permanent delete via DELETE
    del_res = client.delete(f"/api/notes/{note_id}")
    assert del_res.status_code == 200
    assert client.get(f"/api/notes/{note_id}").status_code == 404


def test_pagination_limits_and_page_navigation(client):
    """Pagination splits Alice's 16 active seeded notes cleanly across pages."""
    login_as(client, "alice@vault.local")

    page_1 = client.get("/api/notes?page=1&limit=10").get_json()
    page_2 = client.get("/api/notes?page=2&limit=10").get_json()

    assert len(page_1["notes"]) == 10
    assert page_1["pagination"]["total"] == 16
    assert page_1["pagination"]["total_pages"] == 2
    assert page_1["pagination"]["has_next"] is True
    assert page_1["pagination"]["has_prev"] is False

    assert len(page_2["notes"]) == 6
    assert page_2["pagination"]["has_next"] is False
    assert page_2["pagination"]["has_prev"] is True

    # Ensure no overlap between page 1 and page 2
    ids_p1 = {n["id"] for n in page_1["notes"]}
    ids_p2 = {n["id"] for n in page_2["notes"]}
    assert ids_p1.isdisjoint(ids_p2)


def test_export_markdown_and_json_formats(client):
    """Export returns downloadable Markdown and JSON scoped only to the logged-in user."""
    login_as(client, "bob@vault.local")

    md_res = client.get("/api/export?format=md")
    assert md_res.status_code == 200
    assert "text/markdown" in md_res.content_type
    md_text = md_res.get_data(as_text=True)
    assert "# Personal Knowledge Vault Export" in md_text
    assert "bob@vault.local" in md_text
    assert "Secret Project Roadmap" in md_text
    assert "Python Virtual Environments Checklist" not in md_text  # Alice's note

    json_res = client.get("/api/export?format=json")
    assert json_res.status_code == 200
    exported = json_res.get_json()
    assert exported["account"] == "bob@vault.local"
    assert exported["total_notes"] == 12


def test_data_survives_app_restart(db_file: Path):
    """Notes saved before restarting the Flask app remain intact afterward."""
    app_before = create_app(
        {
            "TESTING": True,
            "DATABASE_PATH": str(db_file),
            "SEED_DB": True,
            "SECRET_KEY": "restart-secret",
        }
    )
    client_before = app_before.test_client()
    login_as(client_before, "alice@vault.local")

    create_res = client_before.post(
        "/api/notes",
        json={"title": "Persistence Proof Note", "body": "Must survive server restart."},
    )
    assert create_res.status_code == 201
    saved_id = create_res.get_json()["note"]["id"]

    # Simulate a fresh app restart pointing at the same SQLite file
    app_after = create_app(
        {
            "TESTING": True,
            "DATABASE_PATH": str(db_file),
            "SEED_DB": True,
            "SECRET_KEY": "restart-secret",
        }
    )
    client_after = app_after.test_client()
    login_as(client_after, "alice@vault.local")

    fetch_res = client_after.get(f"/api/notes/{saved_id}")
    assert fetch_res.status_code == 200
    assert fetch_res.get_json()["note"]["title"] == "Persistence Proof Note"