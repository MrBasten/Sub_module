from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from ..database import SessionLocal
from .auth_schemas import LoginIn, RegisterIn, TokenOut, UserOut
from .auth_service import authenticate_user, create_user_token, register_user

router = APIRouter()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def register(reg_in: RegisterIn, db: Session = Depends(get_db)):
    """Register a new user."""
    return register_user(reg_in, db)

@router.post("/login", response_model=TokenOut)
def login(login_in: LoginIn, db: Session = Depends(get_db)):
    """Authenticate user and return access token."""
    user = authenticate_user(login_in.email, login_in.password, db)
    return create_user_token(user)
