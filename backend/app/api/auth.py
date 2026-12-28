from fastapi import APIRouter, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.api.deps import DB
from app.core.security import create_token, hasher, verify_password
from app.models import User
from app.schemas.auth import Credentials, Token, UserOut

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", status_code=201, response_model=UserOut)
def register(data: Credentials, db: DB) -> User:
    user = User(
        email=data.email.lower(),
        password_hash=hasher.hash(data.password.get_secret_value()),
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "Email already registered") from exc
    return user


@router.post("/login")
def login(data: Credentials, db: DB) -> Token:
    user = db.scalar(select(User).where(User.email == data.email.lower()))
    if (
        not verify_password(
            data.password.get_secret_value(), user.password_hash if user else None
        )
        or not user
    ):
        raise HTTPException(401, "Invalid email or password")
    return Token(access_token=create_token(user.id))
