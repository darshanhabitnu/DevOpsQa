from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.db import get_session
from app.models import Build, Repository, TestRun, User
from app.security.auth import current_user

router = APIRouter(prefix="/stats", tags=["stats"])


@router.get("/overview")
def overview(session: Session = Depends(get_session), _: User = Depends(current_user)):
    def count(model, status):
        return session.query(func.count(model.id)).filter(model.status == status).scalar()
    return {
        "repositories": session.query(func.count(Repository.id)).scalar(),
        "successful_builds": count(Build, "success"),
        "failed_builds": count(Build, "failed"),
        "tests_passed": count(TestRun, "success"),
        "tests_failed": count(TestRun, "failed"),
    }
