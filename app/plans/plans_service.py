from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from ..models import Plan
from .plans_schemas import PlanCreate, PlanUpdate


def get_plans(db: Session):
    """Get all plans"""
    plans = db.query(Plan).all()
    return [_convert_to_api_format(plan) for plan in plans]

def get_plan_by_id(db: Session, plan_id: int):
    """Get plan by ID"""
    plan = db.query(Plan).filter(Plan.id == plan_id).first()
    if not plan:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Plan not found")
    return _convert_to_api_format(plan)

def _convert_to_api_format(plan):
    """Convert Plan model to API format"""
    return {
        "id": plan.id,
        "name": plan.name,
        "price": float(plan.price_cents / 100),
        "billing_cycle": "monthly",
        "description": plan.description
    }

def create_plan(db: Session, plan_data: PlanCreate):
    """Create a new plan"""
    price_cents = int(plan_data.price * 100)

    billing_cycle_days = 30

    db_plan = Plan(
        name=plan_data.name,
        description=plan_data.description,
        price_cents=price_cents,
        billing_cycle_days=billing_cycle_days
    )

    db.add(db_plan)
    db.commit()
    db.refresh(db_plan)

    return _convert_to_api_format(db_plan)

def update_plan(db: Session, plan_id: int, plan_data: PlanUpdate):
    """Update an existing plan"""
    original_plan = db.query(Plan).filter(Plan.id == plan_id).first()
    if not original_plan:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Plan not found")

    if plan_data.name is not None:
        original_plan.name = plan_data.name
    if plan_data.description is not None:
        original_plan.description = plan_data.description
    if plan_data.price is not None:
        original_plan.price_cents = int(plan_data.price * 100)
    db.commit()
    db.refresh(original_plan)

    return _convert_to_api_format(original_plan)

def delete_plan(db: Session, plan_id: int):
    """Delete a plan"""
    plan = db.query(Plan).filter(Plan.id == plan_id).first()
    if not plan:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Plan not found")

    db.delete(plan)
    db.commit()
    return {"message": "Plan deleted successfully"}
