from datetime import datetime, timezone
from pathlib import Path

import yaml

from app.config import settings
from app.db import SessionLocal
from app.models import TestRun
from app.runner import sandbox


def _now() -> datetime:
    return datetime.now(timezone.utc)


def execute(build_id: int, workdir: Path, image: str) -> None:
    """Run the repo's `.devqa.yml` `test:` command in the built image. No config -> no TestRun."""
    cfg_path = Path(workdir) / ".devqa.yml"
    if not cfg_path.is_file():
        return
    with SessionLocal() as s:
        t = TestRun(build_id=build_id, status="running", started_at=_now())
        s.add(t); s.commit()
        try:
            cfg = yaml.safe_load(cfg_path.read_text())
            cmd = cfg["test"]
            if not isinstance(cmd, str) or not cmd.strip():
                raise ValueError("`test` must be a non-empty string")
        except Exception as e:
            t.status, t.log, t.finished_at = "error", f"Invalid .devqa.yml: {e}", _now()
            s.commit()
            return
        try:
            r = sandbox.run(["sh", "-c", cmd], image=image, timeout=settings.TEST_TIMEOUT)
            t.log = r.output + (f"\nTests timed out after {settings.TEST_TIMEOUT}s" if r.timed_out else "")
            t.timed_out = r.timed_out
            t.status = "success" if r.exit_code == 0 and not r.timed_out else "failed"
        except Exception as e:
            t.status, t.log = "error", f"Test runner error: {e}"
        t.finished_at = _now()
        s.commit()
