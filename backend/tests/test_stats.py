import pytest
from fastapi.testclient import TestClient

from app.db import get_session
from app.main import app
from app.models import Build, Repository, TestRun


@pytest.fixture()
def client(session):
    app.dependency_overrides[get_session] = lambda: session
    c = TestClient(app)
    c.post("/auth/register", json={"email": "a@x.io", "password": "pw123456"})
    t = c.post("/auth/login", json={"email": "a@x.io", "password": "pw123456"}).json()["access_token"]
    c.headers["Authorization"] = f"Bearer {t}"
    yield c
    app.dependency_overrides.clear()


def test_empty_is_zeros(client):
    assert client.get("/stats/overview").json() == {
        "repositories": 0, "successful_builds": 0, "failed_builds": 0, "tests_passed": 0, "tests_failed": 0}


def test_counts_exact(client, session):
    r = Repository(full_name="o/r", encrypted_token="x", webhook_secret="s"); session.add(r); session.commit()
    for i, st in enumerate(["success", "success", "failed", "queued", "error"]):
        session.add(Build(repo_id=r.id, commit_sha=f"s{i}", status=st))
    session.commit()
    b = session.query(Build).first()
    session.add_all([TestRun(build_id=b.id, status="success"), TestRun(build_id=b.id, status="failed")])
    session.commit()
    d = client.get("/stats/overview").json()
    assert d == {"repositories": 1, "successful_builds": 2, "failed_builds": 1, "tests_passed": 1, "tests_failed": 1}
