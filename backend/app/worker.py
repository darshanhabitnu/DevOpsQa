from celery import Celery

from app.config import settings

celery_app = Celery("devqa", broker=settings.REDIS_URL, backend=settings.REDIS_URL, include=["app.tasks"])
celery_app.conf.task_always_eager = False


from celery.signals import worker_ready  # noqa: E402


@worker_ready.connect
def _on_ready(**_):
    from app.config import enforce_secure_settings
    from app.recovery import recover_builds
    enforce_secure_settings()
    recover_builds()
