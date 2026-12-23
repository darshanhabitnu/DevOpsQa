import pytest

from app.config import settings
from app.models import Build, Repository, TestRun
from app.runner import build
from app.security.crypto import encrypt
from tests.helpers import make_git_repo

DF = "FROM alpine:3.20\n"


def _go(session, tmp_path, files):
    sha = make_git_repo(tmp_path / "src", files)
    repo = Repository(full_name="o/r", encrypted_token=encrypt("t"), webhook_secret="s",
                      config_json={"clone_url": str(tmp_path / "src")})
    session.add(repo); session.commit()
    b = Build(repo_id=repo.id, commit_sha=sha); session.add(b); session.commit()
    build.execute(b.id)
    session.expire_all()
    return session.get(Build, b.id), session.query(TestRun).filter_by(build_id=b.id).all()


@pytest.fixture(autouse=True)
def _workdir(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "BUILD_WORKDIR", str(tmp_path / "work"))


def test_passing_command(session, tmp_path):
    b, runs = _go(session, tmp_path, {"Dockerfile": DF, ".devqa.yml": 'test: "echo all-good && exit 0"\n'})
    assert b.status == "success" and len(runs) == 1
    assert runs[0].status == "success" and "all-good" in runs[0].log


def test_failing_command(session, tmp_path):
    _, runs = _go(session, tmp_path, {"Dockerfile": DF, ".devqa.yml": 'test: "exit 3"\n'})
    assert runs[0].status == "failed"


def test_no_config_means_no_testrun(session, tmp_path):
    b, runs = _go(session, tmp_path, {"Dockerfile": DF})
    assert b.status == "success" and runs == []


def test_malformed_yaml_is_error(session, tmp_path):
    _, runs = _go(session, tmp_path, {"Dockerfile": DF, ".devqa.yml": "test: [unclosed\n"})
    assert runs[0].status == "error"


def test_test_timeout(session, tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "TEST_TIMEOUT", 3)
    _, runs = _go(session, tmp_path, {"Dockerfile": DF, ".devqa.yml": 'test: "sleep 60"\n'})
    assert runs[0].status == "failed" and runs[0].timed_out is True
