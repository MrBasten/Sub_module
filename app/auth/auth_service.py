from datetime import datetime
from typing import Any, Dict

from sqlalchemy.orm import Session

from .. import models
from .auth_schemas import RegisterIn, UserOut
from .auth_utils import create_access_token, get_password_hash, verify_password


def register_user(reg_in: RegisterIn, db: Session, role: str = "user") -> UserOut:
    """
    Register a new user.

    Args:
        reg_in: Registration input data
        db: Database session

    Returns:
        Created user

    Raises:
        HTTPException: If email already registered
    """
    existing = db.query(models.User).filter(models.User.email == reg_in.email).first()
    if existing:
        from fastapi import HTTPException
        raise HTTPException(status_code=400, detail="Email already registered")

    roles = {
        "user": models.UserRoleEnum.user,
        "admin": models.UserRoleEnum.admin
    }

    role_enum = roles[role]
    if db.query(models.User).count() == 0:
        role_enum = models.UserRoleEnum.admin

    user = models.User(
        email=reg_in.email,
        password_hash=get_password_hash(reg_in.password),
        name=reg_in.name,
        role=role_enum,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user

def authenticate_user(email: str, password: str, db: Session) -> models.User:
    """
    Authenticate a user.

    Args:
        email: User email
        password: User password
        db: Database session

    Returns:
        Authenticated user

    Raises:
        HTTPException: If credentials are invalid
    """
    user = db.query(models.User).filter(models.User.email == email).first()
    if not user or not verify_password(password, user.password_hash):
        from fastapi import HTTPException
        raise HTTPException(status_code=401, detail="Invalid credentials")
    return user

def create_user_token(user: models.User) -> Dict[str, Any]:
    """
    Create access token for a user.

    Args:
        user: User to create token for

    Returns:
        Token data
    """
    token_data = {"sub": str(user.id), "role": user.role}
    access_token = create_access_token(token_data)
    return {"access_token": access_token, "token_type": "bearer"}
