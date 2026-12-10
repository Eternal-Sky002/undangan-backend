import sqlite3

import pytest
from fastapi.testclient import TestClient

from app.database import normalize_database_url
from app.main import create_app


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        (
            "postgres://user:password@host/database",
            "postgresql+psycopg://user:password@host/database",
        ),
        (
            "postgresql://user:password@host/database",
            "postgresql+psycopg://user:password@host/database",
        ),
        (
            "postgresql+psycopg://user:password@host/database",
            "postgresql+psycopg://user:password@host/database",
        ),
        ("sqlite:///./undangan.db", "sqlite:///./undangan.db"),
    ],
)
def test_normalize_database_url(url: str, expected: str):
    assert normalize_database_url(url) == expected


@pytest.fixture
def client(tmp_path):
    database_path = tmp_path / "test.db"
    test_app = create_app(f"sqlite:///{database_path.as_posix()}")
    with TestClient(test_app) as test_client:
        yield test_client


def test_invitation_and_rsvp_crud_are_independent(client: TestClient):
    invitation_response = client.post(
        "/api/invitations", json={"name": "Alya & Bima", "slug": "alya-bima"}
    )
    assert invitation_response.status_code == 201
    invitation = invitation_response.json()
    assert invitation["name"] == "Alya & Bima"
    assert invitation["slug"] == "alya-bima"
    assert invitation["invitation_message"] == (
        "Kepada Yth.\n"
        "Bapak/Ibu/Saudara/i\n\n"
        "Assalamu'alaikum warahmatullahi wabarakatuh\n\n"
        "Dengan penuh kebahagiaan, kami mengundang *Alya & Bima* "
        "untuk hadir di acara pernikahan kami.\n\n"
        "Info lengkap dari acara bisa ditemukan di:\n"
        "http://localhost:5173/alya-bima\n\n"
        "Merupakan suatu kehormatan dan kebahagiaan bagi kami apabila "
        "Bapak/Ibu/Saudara/i berkenan hadir.\n\n"
        "Terima kasih atas perhatian dan doa restunya.\n\n"
        "Wassalamu'alaikum warahmatullahi wabarakatuh"
    )
    assert client.get("/api/invitations/alya-bima").json()["id"] == invitation["id"]
    plain_message = client.get("/api/invitations/alya-bima/message")
    assert plain_message.headers["content-type"].startswith("text/plain")
    assert plain_message.text == invitation["invitation_message"]
    assert "\\n" not in plain_message.text
    assert client.get("/api/invitations").json()[0]["invitation_message"] == (
        invitation["invitation_message"]
    )
    assert client.post(
        "/api/invitations", json={"name": "Undangan lain", "slug": "alya-bima"}
    ).status_code == 409

    created = client.post(
        "/api/rsvps",
        json={
            "guest_name": "Tamu",
            "guest_count": 2,
            "attendance": "yes",
            "message": "Selamat!",
        },
    )
    assert created.status_code == 201
    assert created.json()["guest_count"] == 2
    rsvp_id = created.json()["id"]
    assert len(client.get("/api/rsvps").json()) == 1
    assert client.get(f"/api/rsvps/{rsvp_id}").json()["guest_count"] == 2

    updated = client.patch(
        f"/api/rsvps/{rsvp_id}",
        json={"guest_count": 3, "attendance": "no", "message": "Berhalangan hadir"},
    )
    assert updated.status_code == 200
    assert updated.json()["guest_count"] == 3
    assert updated.json()["attendance"] == "no"
    assert updated.json()["message"] == "Berhalangan hadir"
    assert client.delete(f"/api/rsvps/{rsvp_id}").status_code == 204
    assert client.get(f"/api/rsvps/{rsvp_id}").status_code == 404


def test_invitation_uses_configured_frontend_url(tmp_path):
    database_path = tmp_path / "configured-url.db"
    test_app = create_app(
        f"sqlite:///{database_path.as_posix()}",
        "https://undangan.example/app/",
    )
    with TestClient(test_app) as client:
        response = client.post(
            "/api/invitations",
            json={"name": "Alya & Bima", "slug": "alya-bima"},
        )

    assert response.status_code == 201
    assert "https://undangan.example/app/alya-bima" in response.json()[
        "invitation_message"
    ]


def test_deleting_invitation_does_not_delete_rsvp(client: TestClient):
    client.post("/api/invitations", json={"name": "Nama lama", "slug": "nama-lama"})
    created_rsvp = client.post(
        "/api/rsvps",
        json={"guest_name": "Tamu", "attendance": "no", "message": "Doa terbaik"},
    )
    assert created_rsvp.json()["guest_count"] == 1
    rsvp_id = created_rsvp.json()["id"]

    updated = client.patch(
        "/api/invitations/nama-lama", json={"name": "Nama baru", "slug": "nama-baru"}
    )
    assert updated.status_code == 200
    assert updated.json()["name"] == "Nama baru"
    assert client.delete("/api/invitations/nama-baru").status_code == 204
    assert client.get("/api/invitations/nama-baru").status_code == 404
    assert client.get(f"/api/rsvps/{rsvp_id}").status_code == 200


def test_invalid_slug_and_rsvp_fields_are_rejected(client: TestClient):
    assert client.post(
        "/api/invitations", json={"name": "Nama", "slug": "Nama Tidak Valid"}
    ).status_code == 422
    assert client.post(
        "/api/rsvps",
        json={"guest_name": "Tamu", "attendance": "maybe", "message": "Hai"},
    ).status_code == 422
    assert client.post(
        "/api/rsvps",
        json={
            "guest_name": "Tamu",
            "guest_count": 1.5,
            "attendance": "yes",
            "message": "Hai",
        },
    ).status_code == 422


def test_legacy_rsvp_invitation_foreign_key_is_removed(tmp_path):
    database_path = tmp_path / "legacy.db"
    with sqlite3.connect(database_path) as connection:
        connection.executescript(
            """
            CREATE TABLE invitations (
                id INTEGER NOT NULL PRIMARY KEY,
                name VARCHAR(120) NOT NULL,
                slug VARCHAR(80) NOT NULL,
                created_at DATETIME NOT NULL,
                updated_at DATETIME NOT NULL
            );
            CREATE TABLE rsvps (
                id INTEGER NOT NULL PRIMARY KEY,
                invitation_id INTEGER NOT NULL,
                guest_name VARCHAR(120) NOT NULL,
                attendance VARCHAR(3) NOT NULL,
                message TEXT NOT NULL,
                created_at DATETIME NOT NULL,
                updated_at DATETIME NOT NULL,
                CONSTRAINT check_rsvp_attendance
                    CHECK (attendance IN ('yes', 'no')),
                FOREIGN KEY(invitation_id) REFERENCES invitations (id)
                    ON DELETE CASCADE
            );
            INSERT INTO invitations VALUES (
                1, 'Undangan', 'undangan', '2026-01-01', '2026-01-01'
            );
            INSERT INTO rsvps VALUES (
                1, 1, 'Tamu', 'yes', 'Selamat', '2026-01-01', '2026-01-01'
            );
            """
        )

    test_app = create_app(f"sqlite:///{database_path.as_posix()}")
    with TestClient(test_app) as client:
        assert client.delete("/api/invitations/undangan").status_code == 204

    with sqlite3.connect(database_path) as connection:
        columns = {
            row[1] for row in connection.execute("PRAGMA table_info(rsvps)")
        }
        foreign_keys = list(connection.execute("PRAGMA foreign_key_list(rsvps)"))
        saved_rsvp = connection.execute(
            "SELECT id, guest_name, guest_count, attendance, message FROM rsvps"
        ).fetchone()

    assert "invitation_id" not in columns
    assert foreign_keys == []
    assert saved_rsvp == (1, "Tamu", 1, "yes", "Selamat")
