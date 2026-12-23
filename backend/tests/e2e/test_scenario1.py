"""Scenario 1: webhook -> queue -> real worker -> sandboxed docker build -> tests -> status.

Local variant always runs (needs Docker, Postgres, Redis from docker-compose).
GitHub variant needs E2E_GITHUB_REPO, E2E_GITHUB_TOKEN and a PUBLIC_URL reachable by GitHub.
"""
import base64
import hashlib
import hmac
import json
import os
import subprocess
import sys
import time

import httpx
import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.db import get_session
from app.main import app
from app.models import Build, Repository, TestRun
from app.security.crypto import encrypt
from tests.helpers import make_git_repo

pytestmark = pytest.mark.e2e


def _wait(fn, timeout=240):
    end = time.time() + timeout
    while time.time() < end:
        v = fn()
        if v:
            return v
        time.sleep(2)
    return None


@pytest.fixture()
def worker(tmp_path):
    env = {**os.environ, "BUILD_WORKDIR": str(tmp_path / "work")}
    p = subprocess.Popen([sys.executable, "-m", "celery", "-A", "app.worker.celery_app", "worker", "-l", "warning", "-c", "1"],
                         env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    time.sleep(4)
    yield p
    p.terminate()
    p.wait(timeout=20)


def _signed(client, secret, payload):
    body = json.dumps(payload).encode()
    sig = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    return client.post("/webhooks/github", content=body, headers={
        "X-Hub-Signature-256": sig, "X-GitHub-Event": "push", "Content-Type": "application/json"})


@pytest.mark.parametrize("passing", [True, False])
def test_local_webhook_to_build_to_tests(session, tmp_path, worker, passing):
    test_cmd = "exit 0" if passing else "exit 1"
    sha = make_git_repo(tmp_path / "src", {"Dockerfile": "FROM alpine:3.20\nRUN echo built\n",
                                           ".devqa.yml": f'test: "{test_cmd}"\n'})
    repo = Repository(full_name="e2e/local", encrypted_token=encrypt("unused"), webhook_secret="e2e-secret",
                      config_json={"clone_url": str(tmp_path / "src")})
    session.add(repo); session.commit()
    app.dependency_overrides[get_session] = lambda: session
    try:
        payload = {"ref": "refs/heads/main", "after": sha, "repository": {"full_name": "e2e/local"},
                   "head_commit": {"id": sha, "message": "init", "author": {"name": "t"}, "added": ["Dockerfile"]}}
        assert _signed(TestClient(app), "e2e-secret", payload).status_code == 200
    finally:
        app.dependency_overrides.clear()

    def done():
        session.expire_all()
        b = session.query(Build).filter_by(repo_id=repo.id, commit_sha=sha).first()
        return b if b and b.status not in ("queued", "running") else None
    b = _wait(done)
    assert b is not None, "build never finished (worker not consuming?)"
    assert b.status == "success", b.log
    t = _wait(lambda: (session.expire_all(), session.query(TestRun).filter_by(build_id=b.id).first())[1]
              if session.query(TestRun).filter_by(build_id=b.id).count() else None)
    assert t is not None
    t = _wait(lambda: (session.expire_all(), x := session.query(TestRun).filter_by(build_id=b.id).first(),
                       x if x.status not in ("queued", "running") else None)[2], timeout=60)
    assert t.status == ("success" if passing else "failed")


@pytest.mark.skipif(not (os.environ.get("E2E_GITHUB_REPO") and os.environ.get("E2E_GITHUB_TOKEN")),
                    reason="set E2E_GITHUB_REPO and E2E_GITHUB_TOKEN (and a reachable PUBLIC_URL)")
def test_real_github_push_triggers_build(session, worker):
    name, token = os.environ["E2E_GITHUB_REPO"], os.environ["E2E_GITHUB_TOKEN"]
    app.dependency_overrides[get_session] = lambda: session
    c = TestClient(app)
    c.post("/auth/register", json={"email": "e2e@x.io", "password": "pw123456"})
    tok = c.post("/auth/login", json={"email": "e2e@x.io", "password": "pw123456"}).json()["access_token"]
    c.headers["Authorization"] = f"Bearer {tok}"
    r = c.post("/repos", json={"full_name": name, "token": token})
    assert r.status_code == 200, r.text
    gh = httpx.Client(base_url="https://api.github.com", headers={"Authorization": f"Bearer {token}"})
    path = f"e2e/{int(time.time())}.txt"
    resp = gh.put(f"/repos/{name}/contents/{path}", json={"message": "e2e push", "content": base64.b64encode(b"x").decode()})
    resp.raise_for_status()
    sha = resp.json()["commit"]["sha"]
    repo = session.query(Repository).filter_by(full_name=name).one()

    def done():
        session.expire_all()
        b = session.query(Build).filter_by(repo_id=repo.id, commit_sha=sha).first()
        return b if b and b.status not in ("queued", "running") else None
    b = _wait(done, timeout=300)
    assert b is not None and b.status in ("success", "failed"), "webhook did not arrive or build did not finish"
