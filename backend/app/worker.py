from celery import Celery

from app.config import settings

celery_app = Celery("devqa", broker=settings.REDIS_URL, backend=settings.REDIS_URL, include=["app.tasks"])
celery_app.conf.task_always_eager = False
