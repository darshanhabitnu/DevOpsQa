from datetime import datetime, timedelta, timezone

from app.config import settings
from app.db import SessionLocal
from app.models import Build


def recover_builds(enqueue=None, stale_after: int | None = None) -> None:
    """On worker start: fail builds whose worker died mid-run; re-enqueue builds never picked up."""
    if enqueue is None:
        from app.routers.webhooks import enqueue_build as enqueue
    stale_after = stale_after if stale_after is not None else settings.BUILD_TIMEOUT + settings.TEST_TIMEOUT + 300
    cutoff = datetime.now(timezone.utc) - timedelta(seconds=stale_after)
    with SessionLocal() as s:
        for b in s.query(Build).filter(Build.status == "running", Build.started_at < cutoff):
            b.status, b.finished_at = "error", datetime.now(timezone.utc)
            b.log = (b.log or "") + "\nWorker lost while running this build (marked error by recovery)."
        queued = [b.id for b in s.query(Build).filter(Build.status == "queued")]
        s.commit()
    for bid in queued:
        enqueue(bid)
