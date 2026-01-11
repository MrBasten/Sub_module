from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from ..auth.auth_dependencies import get_current_user, get_db
from ..models import UserRoleEnum
from .promotions_schemas import PromotionCreate, PromotionOut, PromotionUpdate
from .promotions_service import (create_promotion, delete_promotion,
                                 get_promotion_by_id, get_promotions,
                                 update_promotion)

router = APIRouter()

def get_admin_user(current_user: dict = Depends(get_current_user)):
    """Dependency to check if user is admin"""
    if current_user.role != UserRoleEnum.admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only admin users can access this resource"
        )
    return current_user

@router.get("/", response_model=list[PromotionOut])
def read_promotions(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_admin_user)
):
    """Get all promotions (admin only)"""
    promotions = get_promotions(db)
    return promotions

@router.post("/", response_model=PromotionOut)
def create_new_promotion(
    promotion_data: PromotionCreate,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_admin_user)
):
    """Create a new promotion (admin only)"""
    promotion = create_promotion(db, promotion_data)
    return promotion

@router.get("/{promotion_id}", response_model=PromotionOut)
def read_promotion(
    promotion_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_admin_user)
):
    """Get promotion by ID (admin only)"""
    promotion = get_promotion_by_id(db, promotion_id)
    return promotion

@router.put("/{promotion_id}", response_model=PromotionOut)
def update_existing_promotion(
    promotion_id: int,
    promotion_data: PromotionUpdate,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_admin_user)
):
    """Update a promotion (admin only)"""
    promotion = update_promotion(db, promotion_id, promotion_data)
    return promotion

@router.delete("/{promotion_id}")
def delete_existing_promotion(
    promotion_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_admin_user)
):
    """Delete a promotion (admin only)"""
    result = delete_promotion(db, promotion_id)
    return result
