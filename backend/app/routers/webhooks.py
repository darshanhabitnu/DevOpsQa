import hashlib
import hmac
import json

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import get_session
from app.models import Build, Commit, PullRequest, Repository

router = APIRouter(tags=["webhooks"])


def enqueue_build(build_id: int) -> None:
    from app.tasks import run_build
    run_build.delay(build_id)


def _ensure_build(session: Session, repo: Repository, sha: str) -> None:
    """Create a queued build once per (repo, sha); redelivery is a no-op."""
    if session.query(Build).filter_by(repo_id=repo.id, commit_sha=sha).first():
        return
    b = Build(repo_id=repo.id, commit_sha=sha, status="queued")
    session.add(b)
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        return
    try:
        enqueue_build(b.id)
    except Exception:  # queue unavailable: build stays "queued"; recovery re-enqueues on worker start
        pass


@router.post("/webhooks/github")
async def github(request: Request, session: Session = Depends(get_session)):
    raw = await request.body()
    try:
        payload = json.loads(raw)
        full_name = payload["repository"]["full_name"]
    except Exception:
        raise HTTPException(400, "Malformed payload")
    repo = session.query(Repository).filter_by(full_name=full_name).first()
    if not repo:
        raise HTTPException(404, "Unknown repository")
    expected = "sha256=" + hmac.new(repo.webhook_secret.encode(), raw, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, request.headers.get("X-Hub-Signature-256", "")):
        raise HTTPException(401, "Invalid signature")

    event = request.headers.get("X-GitHub-Event", "")
    if event == "push":
        hc = payload.get("head_commit")
        sha = payload.get("after")
        if not hc or not sha or set(sha) == {"0"}:  # branch deletion
            return {"status": "ignored"}
        if not payload.get("ref", "").startswith("refs/heads/"):  # tags etc.
            return {"status": "ignored"}
        branch = payload["ref"].removeprefix("refs/heads/")
        files = sorted(set(hc.get("added", []) + hc.get("modified", []) + hc.get("removed", [])))
        if not session.query(Commit).filter_by(repo_id=repo.id, sha=sha).first():
            session.add(Commit(repo_id=repo.id, sha=sha, message=hc.get("message", ""),
                               author=(hc.get("author") or {}).get("name", ""), branch=branch,
                               changed_files_json=files))
            session.commit()
        _ensure_build(session, repo, sha)
    elif event == "pull_request":
        p = payload["pull_request"]
        pr = session.query(PullRequest).filter_by(repo_id=repo.id, number=p["number"]).first()
        if pr:
            pr.title, pr.state, pr.head_sha = p["title"], p["state"], p["head"]["sha"]
        else:
            session.add(PullRequest(repo_id=repo.id, number=p["number"], title=p["title"],
                                    state=p["state"], head_sha=p["head"]["sha"]))
        session.commit()
        head_repo = ((p["head"].get("repo") or {}).get("full_name") or "").lower()
        if head_repo != repo.full_name.lower():  # fork PR: never run untrusted fork code
            return {"status": "ok", "build": "skipped: fork"}
        if payload.get("action") in ("opened", "synchronize", "reopened"):
            _ensure_build(session, repo, p["head"]["sha"])
    else:
        return {"status": "ignored"}
    return {"status": "ok"}
