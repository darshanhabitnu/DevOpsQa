from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app import audit
from app.db import get_session
from app.models import User
from app.security.auth import (ROLES, _bearer, current_user, hash_password, make_token,
                               verify_password)

router = APIRouter(prefix="/auth", tags=["auth"])


class Creds(BaseModel):
    email: str
    password: str


class Register(Creds):
    role: str = "viewer"


@router.post("/register")
def register(body: Register, session: Session = Depends(get_session), cred=Depends(_bearer)):
    first = session.query(User).count() == 0
    actor = None
    if not first:
        actor = current_user(cred, session)
        if actor.role != "admin":
            raise HTTPException(403, "Forbidden")
    role = "admin" if first else body.role
    if role not in ROLES:
        raise HTTPException(400, "Invalid role")
    if session.query(User).filter_by(email=body.email).first():
        raise HTTPException(409, "Email already registered")
    u = User(email=body.email, password_hash=hash_password(body.password), role=role)
    session.add(u); session.commit()
    audit.log(session, actor or u, "user.create", body.email)
    return {"id": u.id, "email": u.email, "role": u.role}


@router.post("/login")
def login(body: Creds, session: Session = Depends(get_session)):
    u = session.query(User).filter_by(email=body.email).first()
    if not u or not verify_password(body.password, u.password_hash):
        raise HTTPException(401, "Invalid credentials")
    return {"access_token": make_token(u), "role": u.role}


@router.get("/me")
def me(user: User = Depends(current_user)):
    return {"id": user.id, "email": user.email, "role": user.role}
