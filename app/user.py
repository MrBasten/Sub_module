from fastapi import APIRouter, Depends

from . import models
from .auth.auth_dependencies import get_current_user

router = APIRouter()

@router.get("/me")
def read_me(current_user: models.User = Depends(get_current_user)):
    """Return basic info about the authenticated user."""
    return {
        "id": current_user.id,
        "email": current_user.email,
        "role": current_user.role,
    }
