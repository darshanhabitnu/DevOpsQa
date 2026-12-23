from app.worker import celery_app


@celery_app.task(name="run_build")
def run_build(build_id: int) -> None:
    from app.runner import build
    build.execute(build_id)
