import pytest

from app.config import settings
from app.models import Build, Repository
from app.runner import build
from app.security.crypto import encrypt
from tests.helpers import make_git_repo

DOCKERFILE_OK = "FROM alpine:3.20\nRUN echo hello-build ghp_TOKEN123\n"


def _setup(session, tmp_path, files):
    sha = make_git_repo(tmp_path / "src", files)
    repo = Repository(full_name="o/r", encrypted_token=encrypt("ghp_TOKEN123"), webhook_secret="s",
                      config_json={"clone_url": str(tmp_path / "src")})
    session.add(repo); session.commit()
    b = Build(repo_id=repo.id, commit_sha=sha); session.add(b); session.commit()
    return b


@pytest.fixture(autouse=True)
def _workdir(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "BUILD_WORKDIR", str(tmp_path / "work"))


def _run(session, b):
    build.execute(b.id)
    session.expire_all()
    return session.get(Build, b.id)


def test_success_and_token_redacted(session, tmp_path):
    b = _run(session, _setup(session, tmp_path, {"Dockerfile": DOCKERFILE_OK}))
    assert b.status == "success"
    assert "hello-build" in b.log and "ghp_TOKEN123" not in b.log
    assert b.finished_at is not None


def test_no_dockerfile_is_error(session, tmp_path):
    b = _run(session, _setup(session, tmp_path, {"README": "x"}))
    assert b.status == "error" and "Dockerfile not found" in b.log


def test_failing_build_is_failed(session, tmp_path):
    b = _run(session, _setup(session, tmp_path, {"Dockerfile": "FROM alpine:3.20\nRUN exit 1\n"}))
    assert b.status == "failed" and not b.timed_out


def test_timeout_is_failed_and_flagged(session, tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "BUILD_TIMEOUT", 5)
    b = _run(session, _setup(session, tmp_path, {"Dockerfile": "FROM alpine:3.20\nRUN sleep 120\n"}))
    assert b.status == "failed" and b.timed_out is True
