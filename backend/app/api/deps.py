from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, Path
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import token_user_id
from app.models import User, Workspace

DB = Annotated[Session, Depends(get_db)]


def current_user(
    db: DB, credentials: Annotated[HTTPAuthorizationCredentials, Depends(HTTPBearer())]
) -> User:
    try:
        user_id = token_user_id(credentials.credentials)
    except (jwt.InvalidTokenError, ValueError, TypeError):
        user_id = None
    user = db.get(User, user_id) if user_id else None
    if not user:
        raise HTTPException(
            401, "Invalid or expired token", headers={"WWW-Authenticate": "Bearer"}
        )
    return user


CurrentUser = Annotated[User, Depends(current_user)]


def owned_workspace(
    workspace_id: Annotated[int, Path(alias="id", gt=0, le=2147483647)],
    db: DB,
    user: CurrentUser,
) -> Workspace:
    workspace = db.scalar(
        select(Workspace).where(
            Workspace.id == workspace_id, Workspace.owner_id == user.id
        )
    )
    if not workspace:
        raise HTTPException(404, "Workspace not found")
    return workspace


OwnedWorkspace = Annotated[Workspace, Depends(owned_workspace)]
