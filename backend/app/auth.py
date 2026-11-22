from datetime import timedelta, timezone
from uuid import uuid4
import re
import jwt
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field, field_validator
from pwdlib import PasswordHash
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from .config import get_settings
from .db import get_db
from .models import AuthSession, AuditLog, User, utcnow

router = APIRouter(prefix="/api/auth", tags=["Authentication"])
hasher = PasswordHash.recommended()
dummy_hash = hasher.hash("unused-dummy-password-for-timing")
bearer = HTTPBearer(auto_error=False)


class Credentials(BaseModel):
    email: str = Field(min_length=5, max_length=254)
    password: str = Field(min_length=10, max_length=128)

    @field_validator("email")
    @classmethod
    def email_valid(cls, value):
        value = value.strip().lower()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", value):
            raise ValueError("Enter a valid email address")
        return value


class Registration(Credentials):
    name: str = Field(min_length=2, max_length=80)

    @field_validator("name")
    @classmethod
    def valid_name(cls, value):
        if len(value.strip()) < 2:
            raise ValueError("Name must contain at least two non-space characters")
        return value.strip()


def profile(user):
    return {"id": user.id, "email": user.email, "name": user.name, "role": user.role}


def issue_token(db, user):
    settings = get_settings()
    expires = utcnow() + timedelta(minutes=settings.token_minutes)
    sid = uuid4().hex
    db.add(AuthSession(id=sid, user_id=user.id, expires_at=expires))
    db.commit()
    token = jwt.encode({"sub": str(user.id), "jti": sid, "exp": expires, "iat": utcnow(), "iss": "pulseops"}, settings.jwt_secret, algorithm="HS256")
    return {"access_token": token, "token_type": "bearer", "user": profile(user)}


def authenticate(token: str, db: Session):
    try:
        claims = jwt.decode(token, get_settings().jwt_secret, algorithms=["HS256"], issuer="pulseops", options={"require": ["exp", "sub", "jti"]})
        session = db.get(AuthSession, claims["jti"])
        if not session or session.revoked or session.user_id != int(claims["sub"]):
            raise ValueError("Invalid session")
        if session.expires_at.replace(tzinfo=timezone.utc) < utcnow():
            raise ValueError("Expired session")
        user = db.get(User, session.user_id)
        if not user:
            raise ValueError("Missing user")
        return user, session
    except (jwt.PyJWTError, ValueError, TypeError):
        raise HTTPException(401, "Session expired. Please sign in again.")


def current_user(creds: HTTPAuthorizationCredentials | None = Depends(bearer), db: Session = Depends(get_db)):
    if not creds:
        raise HTTPException(401, "Authentication required")
    return authenticate(creds.credentials, db)[0]


def operator(user: User = Depends(current_user)):
    if user.role not in ("operator", "admin"):
        raise HTTPException(403, "Operator role required")
    return user


def admin(user: User = Depends(current_user)):
    if user.role != "admin":
        raise HTTPException(403, "Administrator role required")
    return user


@router.post("/register", status_code=201)
def register(body: Registration, db: Session = Depends(get_db)):
    settings = get_settings()
    if not settings.registration_enabled:
        raise HTTPException(403, "Registration is disabled")
    # Admin bootstrap is an explicit server-side email allowlist, never a client-supplied role.
    role = "admin" if settings.bootstrap_admin_email and body.email == settings.bootstrap_admin_email.lower() else "viewer"
    user = User(email=body.email, name=body.name.strip(), password_hash=hasher.hash(body.password), role=role)
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "This email is already registered")
    return issue_token(db, user)


@router.post("/login")
def login(body: Credentials, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == body.email))
    valid = hasher.verify(body.password, user.password_hash if user else dummy_hash)
    if not user or not valid:
        raise HTTPException(401, "Email or password is incorrect")
    return issue_token(db, user)


@router.get("/me")
def me(user: User = Depends(current_user)):
    return profile(user)


@router.post("/logout")
def logout(creds: HTTPAuthorizationCredentials = Depends(bearer), db: Session = Depends(get_db)):
    if not creds:
        raise HTTPException(401, "Authentication required")
    _, session = authenticate(creds.credentials, db)
    session.revoked = True
    db.commit()
    return {"message": "Signed out"}


class ProfileUpdate(BaseModel):
    name: str = Field(min_length=2, max_length=80)

    @field_validator("name")
    @classmethod
    def valid_name(cls, value):
        return Registration.valid_name(value)


@router.patch("/me")
def update_me(body: ProfileUpdate, user: User = Depends(current_user), db: Session = Depends(get_db)):
    user.name = body.name.strip()
    db.commit()
    return profile(user)
