import secrets

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app import audit
from app.config import settings
from app.db import get_session
from app.integrations.github import GitHubClient, GitHubError
from app.models import Build, Commit, PullRequest, Repository, TestRun, User
from app.security.auth import current_user, require_role
from app.security.crypto import decrypt, encrypt

router = APIRouter(tags=["repos"])
FILES_FOR_LATEST = 10


class Connect(BaseModel):
    full_name: str
    token: str


def _out(r: Repository) -> dict:
    return {"id": r.id, "provider": r.provider, "full_name": r.full_name,
            "default_branch": r.default_branch, "branches": r.branches_json}


def sync_repo(session: Session, repo: Repository, client: GitHubClient | None = None) -> None:
    gh = client or GitHubClient(decrypt(repo.encrypted_token))
    repo.branches_json = gh.list_branches(repo.full_name)
    for i, c in enumerate(gh.list_commits(repo.full_name, repo.default_branch)):
        if session.query(Commit).filter_by(repo_id=repo.id, sha=c["sha"]).first():
            continue
        files = gh.get_commit_files(repo.full_name, c["sha"]) if i < FILES_FOR_LATEST else []
        session.add(Commit(repo_id=repo.id, sha=c["sha"], message=c["message"], author=c["author"],
                           branch=repo.default_branch, changed_files_json=files))
    for p in gh.list_pull_requests(repo.full_name):
        pr = session.query(PullRequest).filter_by(repo_id=repo.id, number=p["number"]).first()
        if pr:
            pr.title, pr.state, pr.head_sha = p["title"], p["state"], p["head_sha"]
        else:
            session.add(PullRequest(repo_id=repo.id, **p))
    session.commit()


@router.post("/repos")
def connect(body: Connect, session: Session = Depends(get_session),
            user: User = Depends(require_role("admin", "maintainer"))):
    if session.query(Repository).filter_by(full_name=body.full_name).first():
        raise HTTPException(409, "Repository already connected")
    gh = GitHubClient(body.token)
    try:
        info = gh.get_repo(body.full_name)
    except GitHubError as e:
        raise HTTPException(400, str(e))
    canonical = info.get("full_name", body.full_name)
    if session.query(Repository).filter_by(full_name=canonical).first():
        raise HTTPException(409, "Repository already connected")
    repo = Repository(full_name=canonical, default_branch=info.get("default_branch", "main"),
                      encrypted_token=encrypt(body.token), webhook_secret=secrets.token_hex(24))
    session.add(repo); session.commit()
    warning = None
    try:
        gh.create_webhook(repo.full_name, f"{settings.PUBLIC_URL}/webhooks/github", repo.webhook_secret)
    except GitHubError as e:
        warning = f"Webhook not registered: {e}"
    try:
        sync_repo(session, repo, gh)
    except GitHubError as e:
        warning = (warning or "") + f" Sync failed: {e}"
    audit.log(session, user, "repo.connect", repo.full_name)
    out = _out(repo)
    out["warning"] = warning
    return out


@router.get("/repos")
def list_repos(session: Session = Depends(get_session), _: User = Depends(current_user)):
    return [_out(r) for r in session.query(Repository).order_by(Repository.id)]


def _repo(session: Session, repo_id: int) -> Repository:
    r = session.get(Repository, repo_id)
    if not r:
        raise HTTPException(404, "Repository not found")
    return r


@router.get("/repos/{repo_id}")
def get_repo(repo_id: int, session: Session = Depends(get_session), _: User = Depends(current_user)):
    return _out(_repo(session, repo_id))


@router.post("/repos/{repo_id}/sync")
def sync(repo_id: int, session: Session = Depends(get_session),
         user: User = Depends(require_role("admin", "maintainer"))):
    repo = _repo(session, repo_id)
    try:
        sync_repo(session, repo)
    except GitHubError as e:
        raise HTTPException(502, str(e))
    audit.log(session, user, "repo.sync", repo.full_name)
    return _out(repo)


@router.get("/repos/{repo_id}/commits")
def commits(repo_id: int, session: Session = Depends(get_session), _: User = Depends(current_user)):
    _repo(session, repo_id)
    rows = session.query(Commit).filter_by(repo_id=repo_id).order_by(Commit.id.desc()).limit(100)
    return [{"sha": c.sha, "message": c.message, "author": c.author, "branch": c.branch,
             "changed_files": c.changed_files_json} for c in rows]


@router.get("/repos/{repo_id}/pulls")
def pulls(repo_id: int, session: Session = Depends(get_session), _: User = Depends(current_user)):
    _repo(session, repo_id)
    return [{"number": p.number, "title": p.title, "state": p.state, "head_sha": p.head_sha}
            for p in session.query(PullRequest).filter_by(repo_id=repo_id).order_by(PullRequest.number.desc())]


def _build_out(b: Build, session: Session, with_log: bool = False) -> dict:
    t = session.query(TestRun).filter_by(build_id=b.id).order_by(TestRun.id.desc()).first()
    d = {"id": b.id, "commit_sha": b.commit_sha, "status": b.status, "timed_out": b.timed_out,
         "started_at": b.started_at, "finished_at": b.finished_at,
         "test_status": t.status if t else None}
    if with_log:
        d["log"] = b.log
        d["test_log"] = t.log if t else None
    return d


@router.get("/repos/{repo_id}/builds")
def builds(repo_id: int, session: Session = Depends(get_session), _: User = Depends(current_user)):
    _repo(session, repo_id)
    rows = session.query(Build).filter_by(repo_id=repo_id).order_by(Build.id.desc()).limit(100)
    return [_build_out(b, session) for b in rows]


@router.get("/builds/{build_id}")
def build_detail(build_id: int, session: Session = Depends(get_session), _: User = Depends(current_user)):
    b = session.get(Build, build_id)
    if not b:
        raise HTTPException(404, "Build not found")
    return _build_out(b, session, with_log=True)
