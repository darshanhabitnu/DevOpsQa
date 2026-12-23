from sqlalchemy.orm import Session

from app.models import AuditLog, User


def log(session: Session, user: User | None, action: str, target: str = "") -> None:
    session.add(AuditLog(user_id=user.id if user else None, action=action, target=target))
    session.commit()
