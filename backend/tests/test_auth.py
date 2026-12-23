import pytest
from fastapi import Depends
from fastapi.testclient import TestClient

from app.db import get_session
from app.main import app
from app.models import AuditLog
from app.security.auth import require_role


@pytest.fixture()
def client(session):
    app.dependency_overrides[get_session] = lambda: session
    yield TestClient(app)
    app.dependency_overrides.clear()


def _token(client, email, pw="pw123456"):
    return client.post("/auth/login", json={"email": email, "password": pw}).json()["access_token"]


def _h(t):
    return {"Authorization": f"Bearer {t}"}


def test_login_failure_401(client):
    client.post("/auth/register", json={"email": "a@x.io", "password": "pw123456"})
    r = client.post("/auth/login", json={"email": "a@x.io", "password": "wrong"})
    assert r.status_code == 401


def test_first_user_admin_then_register_requires_admin(client):
    assert client.post("/auth/register", json={"email": "a@x.io", "password": "pw123456"}).json()["role"] == "admin"
    assert client.post("/auth/register", json={"email": "b@x.io", "password": "pw123456"}).status_code == 401
    t = _token(client, "a@x.io")
    r = client.post("/auth/register", json={"email": "b@x.io", "password": "pw123456", "role": "viewer"}, headers=_h(t))
    assert r.status_code == 200 and r.json()["role"] == "viewer"


def test_viewer_forbidden_and_no_audit(client, session):
    client.post("/auth/register", json={"email": "a@x.io", "password": "pw123456"})
    ta = _token(client, "a@x.io")
    client.post("/auth/register", json={"email": "v@x.io", "password": "pw123456", "role": "viewer"}, headers=_h(ta))
    n = session.query(AuditLog).count()
    r = client.post("/auth/register", json={"email": "c@x.io", "password": "pw123456", "role": "viewer"},
                    headers=_h(_token(client, "v@x.io")))
    assert r.status_code == 403
    assert session.query(AuditLog).count() == n


def test_admin_register_writes_audit(client, session):
    client.post("/auth/register", json={"email": "a@x.io", "password": "pw123456"})
    ta = _token(client, "a@x.io")
    client.post("/auth/register", json={"email": "m@x.io", "password": "pw123456", "role": "maintainer"}, headers=_h(ta))
    assert session.query(AuditLog).filter_by(action="user.create", target="m@x.io").count() == 1
