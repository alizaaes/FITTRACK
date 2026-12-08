import os
import tempfile
import pytest
from app import app
from database import init_db

@pytest.fixture()
def client(monkeypatch):
    fd, path = tempfile.mkstemp()
    os.close(fd)
    monkeypatch.setattr(app, "config", {**app.config, "TESTING": True, "DATABASE": path, "SECRET_KEY": "test-secret"})
    init_db(path)
    with app.test_client() as client:
        yield client
    os.unlink(path)

def test_login_page(client):
    response = client.get("/login")
    assert response.status_code == 200

def test_member_can_register(client):
    response = client.post("/register", data={
        "name": "Test Member", "email": "member@example.com", "password": "password123"
    }, follow_redirects=True)
    assert response.status_code == 200
    assert b"Account created" in response.data

def test_dashboard_requires_login(client):
    response = client.get("/dashboard")
    assert response.status_code == 302
