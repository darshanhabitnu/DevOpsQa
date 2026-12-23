import hashlib
import hmac
import json

import pytest
from fastapi.testclient import TestClient

from app.db import get_session
from app.main import app
from app.models import Build, Commit, Repository


@pytest.fixture()
def setup(session, monkeypatch):
    calls = []
    monkeypatch.setattr("app.routers.webhooks.enqueue_build", lambda bid: calls.append(bid))
    app.dependency_overrides[get_session] = lambda: session
    r = Repository(full_name="o/r", encrypted_token="x", webhook_secret="s3cret")
    session.add(r); session.commit()
    yield TestClient(app), calls
    app.dependency_overrides.clear()


def _post(client, payload, secret="s3cret", event="push"):
    body = json.dumps(payload).encode()
    sig = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    return client.post("/webhooks/github", content=body,
                       headers={"X-Hub-Signature-256": sig, "X-GitHub-Event": event, "Content-Type": "application/json"})


PUSH = {"ref": "refs/heads/main", "after": "abc123", "repository": {"full_name": "o/r"},
        "head_commit": {"id": "abc123", "message": "m", "author": {"name": "Ann"},
                        "added": ["a.py"], "modified": ["b.py"], "removed": []}}


def test_bad_signature_401(setup):
    client, calls = setup
    assert _post(client, PUSH, secret="wrong").status_code == 401
    assert calls == []


def test_push_creates_commit_and_one_build_even_if_redelivered(setup, session):
    client, calls = setup
    assert _post(client, PUSH).status_code == 200
    assert _post(client, PUSH).status_code == 200
    assert session.query(Build).count() == 1 and len(calls) == 1
    c = session.query(Commit).one()
    assert sorted(c.changed_files_json) == ["a.py", "b.py"]


def test_unknown_repo_404(setup):
    client, _ = setup
    p = {**PUSH, "repository": {"full_name": "x/unknown"}}
    assert _post(client, p).status_code == 404


def test_pull_request_event_updates_pr_and_builds_head(setup, session):
    client, calls = setup
    pr = {"action": "opened", "repository": {"full_name": "o/r"},
          "pull_request": {"number": 5, "title": "T", "state": "open", "head": {"sha": "def456", "repo": {"full_name": "o/r"}}}}
    assert _post(client, pr, event="pull_request").status_code == 200
    assert session.query(Build).filter_by(commit_sha="def456").count() == 1
