import shutil
from datetime import datetime, timezone
from pathlib import Path

from app.config import settings
from app.db import SessionLocal
from app.models import Build, Repository
from app.runner import sandbox
from app.security.crypto import decrypt, redact


def _now() -> datetime:
    return datetime.now(timezone.utc)


def execute(build_id: int) -> None:
    """Clone, docker build, record real result; on success run the repo's tests."""
    with SessionLocal() as s:
        claimed = s.query(Build).filter(Build.id == build_id, Build.status == "queued").update(
            {"status": "running", "started_at": _now(), "log": ""})
        s.commit()
        if not claimed:  # already running/finished (redelivery or recovery): never run twice
            return
        b = s.get(Build, build_id)
        repo = s.get(Repository, b.repo_id)
        token = ""
        work = Path(settings.BUILD_WORKDIR) / f"build-{b.id}"
        logs: list[str] = []
        status, timed_out = "error", False
        try:
            token = decrypt(repo.encrypted_token)
            clone_url = repo.config_json.get("clone_url") or f"https://github.com/{repo.full_name}.git"
            shutil.rmtree(work, ignore_errors=True)
            work.parent.mkdir(parents=True, exist_ok=True)
            git_env = {"GIT_TERMINAL_PROMPT": "0"}
            if token and clone_url.startswith("https://"):
                import base64
                basic = base64.b64encode(f"x-access-token:{token}".encode()).decode()
                git_env.update({"GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "http.extraheader",
                                "GIT_CONFIG_VALUE_0": f"AUTHORIZATION: basic {basic}"})
            r = sandbox.run(["git", "clone", "--quiet", clone_url, str(work)], timeout=300, env=git_env)
            logs.append(r.output)
            if r.exit_code != 0:
                raise RuntimeError("git clone failed")
            r = sandbox.run(["git", "checkout", "--quiet", b.commit_sha], workdir=work, timeout=60)
            logs.append(r.output)
            if r.exit_code != 0:
                raise RuntimeError(f"git checkout {b.commit_sha} failed")
            if not (work / "Dockerfile").is_file():
                logs.append("Dockerfile not found in repository root")
                raise RuntimeError("Dockerfile not found")
            tag = f"devqa/build-{b.id}:{b.commit_sha[:7]}"
            r = sandbox.run(["docker", "build", "--memory", "1g", "--cpu-quota", "100000", "-t", tag, "."], workdir=work,
                            timeout=settings.BUILD_TIMEOUT)
            logs.append(r.output)
            timed_out = r.timed_out
            status = "success" if r.exit_code == 0 and not r.timed_out else "failed"
            if timed_out:
                logs.append(f"Build timed out after {settings.BUILD_TIMEOUT}s")
            b.log = redact("\n".join(logs), [token])
            b.status, b.timed_out, b.finished_at = status, timed_out, _now()
            s.commit()
            if status == "success":
                from app.runner import testrun
                testrun.execute(b.id, work, tag)
        except Exception as e:  # infrastructure/config problem, not a code failure
            logs.append(f"ERROR: {e}")
            b.log = redact("\n".join(logs), [token])
            b.status, b.timed_out, b.finished_at = "error", False, _now()
            s.commit()
        finally:
            shutil.rmtree(work, ignore_errors=True)
