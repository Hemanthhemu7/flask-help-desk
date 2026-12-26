"""Automated tests for the Flask + SQLite IT Help Desk."""

import pytest

from app import create_app


@pytest.fixture
def app(tmp_path):
    db_file = tmp_path / "test_helpdesk.db"
    application = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "test-secret",
            "DATABASE": str(db_file),
        }
    )
    return application


@pytest.fixture
def client(app):
    return app.test_client()


def login(client, username, password):
    return client.post(
        "/login",
        data={"username": username, "password": password},
        follow_redirects=True,
    )


def test_health_endpoint(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.get_json() == {"status": "ok"}


def test_api_requires_auth(client):
    res = client.get("/api/tickets")
    assert res.status_code == 401


def test_employee_registration_and_ticket_flow(client):
    res = client.post(
        "/register",
        data={"username": "alice", "password": "password123"},
        follow_redirects=True,
    )
    assert res.status_code == 200
    assert b"Account created" in res.data

    res = login(client, "alice", "password123")
    assert res.status_code == 200

    # Create a ticket via REST API
    create_res = client.post(
        "/api/tickets",
        json={
            "title": "Laptop Wi-Fi disconnects",
            "description": "Drops every 10 minutes on 3rd floor.",
            "category": "Network",
            "priority": "High",
        },
    )
    assert create_res.status_code == 201
    ticket = create_res.get_json()
    assert ticket["status"] == "Open"
    assert ticket["creator_name"] == "alice"

    # Employee cannot delete ticket
    del_res = client.delete(f"/api/tickets/{ticket['id']}")
    assert del_res.status_code == 403

    # Stats endpoint reflects created ticket
    stats = client.get("/api/stats").get_json()
    assert stats["total"] == 1
    assert stats["by_status"]["Open"] == 1


def test_admin_assign_and_technician_status_update(client):
    login(client, "employee", "employee123")
    created = client.post(
        "/api/tickets",
        json={
            "title": "Printer offline",
            "description": "Office printer shows offline.",
            "category": "Hardware",
            "priority": "Medium",
        },
    ).get_json()
    ticket_id = created["id"]
    client.post("/logout")

    # Admin assigns to technician (seeded id=3: admin=1, employee=2, technician=3)
    login(client, "admin", "admin123")
    patch_res = client.patch(
        f"/api/tickets/{ticket_id}",
        json={"assigned_to": 3, "status": "In Progress"},
    )
    assert patch_res.status_code == 200
    assert patch_res.get_json()["assignee_name"] == "technician"
    assert patch_res.get_json()["status"] == "In Progress"
    client.post("/logout")

    # Technician resolves assigned ticket
    login(client, "technician", "tech123")
    tech_list = client.get("/api/tickets").get_json()
    assert len(tech_list) == 1

    resolve_res = client.patch(
        f"/api/tickets/{ticket_id}",
        json={"status": "Resolved"},
    )
    assert resolve_res.status_code == 200
    assert resolve_res.get_json()["status"] == "Resolved"

    # CSV export works
    csv_res = client.get("/tickets/export")
    assert csv_res.status_code == 200
    assert "text/csv" in csv_res.content_type
    assert b"Printer offline" in csv_res.data
    client.post("/logout")

    # Admin deletes ticket
    login(client, "admin", "admin123")
    del_res = client.delete(f"/api/tickets/{ticket_id}")
    assert del_res.status_code == 200
    assert del_res.get_json()["deleted"] is True


def test_role_isolation_on_tickets(client):
    login(client, "employee", "employee123")
    created = client.post(
        "/api/tickets",
        json={
            "title": "Password reset",
            "description": "Locked out of email.",
            "category": "Account Access",
            "priority": "Critical",
        },
    ).get_json()
    client.post("/logout")

    # Unassigned technician cannot view employee's ticket
    login(client, "technician", "tech123")
    res = client.get(f"/api/tickets/{created['id']}")
    assert res.status_code == 403


def test_invalid_ticket_validation(client):
    login(client, "employee", "employee123")
    res = client.post(
        "/api/tickets",
        json={
            "title": "",
            "description": "Missing title",
            "category": "Software",
            "priority": "Low",
        },
    )
    assert res.status_code == 400
