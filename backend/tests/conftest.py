import os

os.environ["DATABASE_URL"] = os.environ.get(
    "TEST_DATABASE_URL", "postgresql+psycopg://devqa:devqa@localhost:5432/devqa_test"
)
os.environ["ALLOW_INSECURE_DEFAULTS"] = "1"
import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import text

from app.db import SessionLocal, engine


@pytest.fixture(scope="session", autouse=True)
def _schema():
    with engine.begin() as c:
        c.execute(text("drop schema public cascade; create schema public"))
    command.upgrade(Config("alembic.ini"), "head")
    yield


@pytest.fixture()
def session():
    with SessionLocal() as s:
        yield s
        s.rollback()
        for t in ["audit_logs", "test_runs", "builds", "pull_requests", "commits", "repositories", "users"]:
            s.execute(text(f"delete from {t}"))
        s.commit()
