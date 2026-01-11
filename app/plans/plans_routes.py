from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from ..auth.auth_dependencies import get_current_user, get_db
from ..models import UserRoleEnum
from .plans_schemas import PlanCreate, PlanOut, PlanUpdate
from .plans_service import (create_plan, delete_plan, get_plan_by_id,
                            get_plans, update_plan)

router = APIRouter()

def get_admin_user(current_user: dict = Depends(get_current_user)):
    """Dependency to check if user is admin"""
    if current_user.role != UserRoleEnum.admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only admin users can access this resource"
        )
    return current_user

@router.get("/", response_model=list[PlanOut])
def read_plans(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """Get all plans (admin only)"""
    plans = get_plans(db)
    return plans

@router.post("/", response_model=PlanOut)
def create_new_plan(
    plan_data: PlanCreate,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_admin_user)
):
    """Create a new plan (admin only)"""
    plan = create_plan(db, plan_data)
    return plan

@router.get("/{plan_id}", response_model=PlanOut)
def read_plan(
    plan_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_admin_user)
):
    """Get plan by ID (admin only)"""
    plan = get_plan_by_id(db, plan_id)
    return plan

@router.put("/{plan_id}", response_model=PlanOut)
def update_existing_plan(
    plan_id: int,
    plan_data: PlanUpdate,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_admin_user)
):
    """Update a plan (admin only)"""

    plan = update_plan(db, plan_id, plan_data)
    return plan

@router.delete("/{plan_id}")
def delete_existing_plan(
    plan_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_admin_user)
):
    """Delete a plan (admin only)"""
    result = delete_plan(db, plan_id)
    return result
