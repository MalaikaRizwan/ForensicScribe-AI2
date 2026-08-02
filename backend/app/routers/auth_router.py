from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from .. import models, schemas, security, audit
from ..database import get_db

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=schemas.Token)
def register(payload: schemas.UserCreate, db: Session = Depends(get_db)):
    """Registers a new user. In a real deployment, restrict this to administrators only
    (left open here for local demo bootstrap -- lock down before any shared deployment)."""
    if payload.role not in security.ROLES:
        raise HTTPException(400, f"role must be one of {security.ROLES}")
    existing = db.query(models.User).filter(models.User.username == payload.username).first()
    if existing:
        raise HTTPException(400, "username already exists")
    user = models.User(
        username=payload.username,
        password_hash=security.hash_password(payload.password),
        role=payload.role,
        full_name=payload.full_name,
    )
    db.add(user)
    db.commit()
    audit.log_event(db, payload.username, "user_registered", "User", user.id)
    token = security.create_access_token(user.username, user.role)
    return schemas.Token(access_token=token, role=user.role)


@router.post("/login", response_model=schemas.Token)
def login(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    user = db.query(models.User).filter(models.User.username == form_data.username).first()
    if not user or not security.verify_password(form_data.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Incorrect username or password")
    token = security.create_access_token(user.username, user.role)
    audit.log_event(db, user.username, "login", "User", user.id)
    return schemas.Token(access_token=token, role=user.role)
