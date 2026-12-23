import httpx
import pytest
import respx
from fastapi.testclient import TestClient

from app.db import get_session
from app.main import app
from app.models import Commit, Repository
from app.security.crypto import decrypt

API = "https://api.github.com"


@pytest.fixture()
def client(session):
    app.dependency_overrides[get_session] = lambda: session
    c = TestClient(app)
    c.post("/auth/register", json={"email": "a@x.io", "password": "pw123456"})
    t = c.post("/auth/login", json={"email": "a@x.io", "password": "pw123456"}).json()["access_token"]
    c.headers["Authorization"] = f"Bearer {t}"
    yield c
    app.dependency_overrides.clear()


def _mock_github():
    respx.get(f"{API}/repos/o/r").mock(return_value=httpx.Response(200, json={"full_name": "o/r", "default_branch": "main"}))
    respx.get(f"{API}/repos/o/r/branches").mock(return_value=httpx.Response(200, json=[{"name": "main"}, {"name": "dev"}]))
    respx.get(f"{API}/repos/o/r/commits").mock(return_value=httpx.Response(200, json=[
        {"sha": "abc", "commit": {"message": "m", "author": {"name": "Ann"}}}]))
    respx.get(f"{API}/repos/o/r/commits/abc").mock(return_value=httpx.Response(200, json={"files": [{"filename": "a.py"}]}))
    respx.get(f"{API}/repos/o/r/pulls").mock(return_value=httpx.Response(200, json=[
        {"number": 1, "title": "t", "state": "open", "head": {"sha": "abc"}}]))
    respx.post(f"{API}/repos/o/r/hooks").mock(return_value=httpx.Response(201, json={"id": 9}))


@respx.mock
def test_connect_invalid_token_400_nothing_stored(client, session):
    respx.get(f"{API}/repos/o/r").mock(return_value=httpx.Response(401, json={"message": "Bad credentials"}))
    r = client.post("/repos", json={"full_name": "o/r", "token": "bad"})
    assert r.status_code == 400
    assert session.query(Repository).count() == 0


@respx.mock
def test_connect_valid_encrypts_token_and_syncs(client, session):
    _mock_github()
    r = client.post("/repos", json={"full_name": "o/r", "token": "ghp_SECRET"})
    assert r.status_code == 200
    assert "ghp_SECRET" not in r.text and "encrypted_token" not in r.text
    repo = session.query(Repository).one()
    assert repo.encrypted_token != "ghp_SECRET" and decrypt(repo.encrypted_token) == "ghp_SECRET"
    c = session.query(Commit).one()
    assert c.sha == "abc" and c.changed_files_json == ["a.py"]
    assert client.get(f"/repos/{repo.id}/pulls").json()[0]["number"] == 1
    assert [b for b in client.get(f"/repos/{repo.id}").json()["branches"]] == ["main", "dev"]


def test_viewer_cannot_connect(client, session):
    client.post("/auth/register", json={"email": "v@x.io", "password": "pw123456", "role": "viewer"})
    t = client.post("/auth/login", json={"email": "v@x.io", "password": "pw123456"}).json()["access_token"]
    r = client.post("/repos", json={"full_name": "o/r", "token": "x"}, headers={"Authorization": f"Bearer {t}"})
    assert r.status_code == 403
