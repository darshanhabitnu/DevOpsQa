from datetime import datetime, timedelta, timezone

import httpx
import pytest
import respx
from fastapi.testclient import TestClient

from app.config import Settings
from app.db import get_session
from app.main import app
from app.models import Build, Repository
from app.recovery import recover_builds
from app.runner import build
from tests.test_webhooks import PUSH, _post
from tests.test_webhooks import setup  # noqa: F401  (fixture)
from tests.test_repos_api import client as repos_client  # noqa: F401  (fixture)

API = "https://api.github.com"


def test_insecure_defaults_rejected():
    from app.config import insecure_defaults
    assert insecure_defaults(Settings(_env_file=None)) != []
    ok = Settings(_env_file=None, JWT_SECRET="x" * 40, WEBHOOK_SECRET="y" * 40,
                  SECRET_KEY_FERNET="Z" * 43 + "=")
    assert insecure_defaults(ok) == []


def test_fork_pr_is_not_built(setup, session):  # noqa: F811
    client, calls = setup
    pr = {"action": "opened", "repository": {"full_name": "o/r"},
          "pull_request": {"number": 9, "title": "evil", "state": "open",
                           "head": {"sha": "f0rk", "repo": {"full_name": "attacker/r"}}}}
    assert _post(client, pr, event="pull_request").status_code == 200
    assert session.query(Build).count() == 0 and calls == []


def test_tag_push_ignored(setup, session):  # noqa: F811
    client, calls = setup
    assert _post(client, {**PUSH, "ref": "refs/tags/v1"}).status_code == 200
    assert session.query(Build).count() == 0


def test_enqueue_failure_keeps_queued_build_and_returns_200(setup, session, monkeypatch):  # noqa: F811
    client, _ = setup
    def boom(_): raise RuntimeError("redis down")
    monkeypatch.setattr("app.routers.webhooks.enqueue_build", boom)
    assert _post(client, PUSH).status_code == 200
    assert session.query(Build).one().status == "queued"


def test_recover_reaps_stale_running_and_requeues_queued(session):
    r = Repository(full_name="o/r", encrypted_token="x", webhook_secret="s"); session.add(r); session.commit()
    old = datetime.now(timezone.utc) - timedelta(hours=5)
    session.add_all([Build(repo_id=r.id, commit_sha="run", status="running", started_at=old),
                     Build(repo_id=r.id, commit_sha="fresh", status="running", started_at=datetime.now(timezone.utc)),
                     Build(repo_id=r.id, commit_sha="q", status="queued")])
    session.commit()
    enq = []
    recover_builds(enqueue=enq.append, stale_after=3600)
    session.expire_all()
    by = {b.commit_sha: b for b in session.query(Build)}
    assert by["run"].status == "error" and "worker" in by["run"].log.lower()
    assert by["fresh"].status == "running"
    assert enq == [by["q"].id]


def test_execute_is_noop_unless_queued(session):
    r = Repository(full_name="o/r", encrypted_token="x", webhook_secret="s"); session.add(r); session.commit()
    b = Build(repo_id=r.id, commit_sha="a", status="running"); session.add(b); session.commit()
    build.execute(b.id)
    session.expire_all()
    assert session.get(Build, b.id).status == "running"


def test_undecryptable_token_ends_in_error_not_stuck(session):
    r = Repository(full_name="o/r", encrypted_token="garbage", webhook_secret="s"); session.add(r); session.commit()
    b = Build(repo_id=r.id, commit_sha="a"); session.add(b); session.commit()
    build.execute(b.id)
    session.expire_all()
    assert session.get(Build, b.id).status == "error"


@respx.mock
def test_repo_name_stored_canonical(repos_client, session):  # noqa: F811
    respx.get(f"{API}/repos/O/R").mock(return_value=httpx.Response(200, json={"full_name": "o/r", "default_branch": "main"}))
    for path in ("branches", "commits", "pulls"):
        respx.get(f"{API}/repos/o/r/{path}").mock(return_value=httpx.Response(200, json=[]))
    respx.post(f"{API}/repos/o/r/hooks").mock(return_value=httpx.Response(201, json={"id": 1}))
    assert repos_client.post("/repos", json={"full_name": "O/R", "token": "t"}).status_code == 200
    assert session.query(Repository).one().full_name == "o/r"
