from datetime import datetime

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from ..models import Promotion
from .promotions_schemas import PromotionCreate, PromotionUpdate


def get_promotions(db: Session):
    """Get all promotions"""
    promotions = db.query(Promotion).all()
    return promotions

def get_promotion_by_id(db: Session, promotion_id: int):
    """Get promotion by ID"""
    promotion = db.query(Promotion).filter(Promotion.id == promotion_id).first()
    if not promotion:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Promotion not found")
    return promotion

def create_promotion(db: Session, promotion_data: PromotionCreate):
    """Create a new promotion"""
    if promotion_data.discount_percent < 0 or promotion_data.discount_percent > 100:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Discount percent must be between 0 and 100"
        )

    if promotion_data.end_date <= promotion_data.start_date:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="End date must be after start date"
        )

    existing_promotion = db.query(Promotion).filter(Promotion.code == promotion_data.code).first()
    if existing_promotion:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Promotion code already exists"
        )

    db_promotion = Promotion(
        code=promotion_data.code,
        discount_percent=promotion_data.discount_percent,
        start_date=promotion_data.start_date,
        end_date=promotion_data.end_date,
        description=promotion_data.description
    )

    db.add(db_promotion)
    db.commit()
    db.refresh(db_promotion)

    return db_promotion

def update_promotion(db: Session, promotion_id: int, promotion_data: PromotionUpdate):
    """Update an existing promotion"""
    original_promotion = db.query(Promotion).filter(Promotion.id == promotion_id).first()
    if not original_promotion:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Promotion not found")

    if promotion_data.discount_percent is not None:
        if promotion_data.discount_percent < 0 or promotion_data.discount_percent > 100:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Discount percent must be between 0 and 100"
            )
        original_promotion.discount_percent = promotion_data.discount_percent

    if promotion_data.start_date is not None or promotion_data.end_date is not None:
        start_date = promotion_data.start_date if promotion_data.start_date is not None else original_promotion.start_date
        end_date = promotion_data.end_date if promotion_data.end_date is not None else original_promotion.end_date

        if end_date <= start_date:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="End date must be after start date"
            )

    if promotion_data.code is not None:
        existing_promotion = db.query(Promotion).filter(
            Promotion.code == promotion_data.code,
            Promotion.id != promotion_id
        ).first()
        if existing_promotion:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Promotion code already exists"
            )
        original_promotion.code = promotion_data.code

    if promotion_data.start_date is not None:
        original_promotion.start_date = promotion_data.start_date

    if promotion_data.end_date is not None:
        original_promotion.end_date = promotion_data.end_date

    if promotion_data.description is not None:
        original_promotion.description = promotion_data.description

    db.commit()
    db.refresh(original_promotion)

    return original_promotion

def delete_promotion(db: Session, promotion_id: int):
    """Delete a promotion"""
    promotion = db.query(Promotion).filter(Promotion.id == promotion_id).first()
    if not promotion:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Promotion not found")

    db.delete(promotion)
    db.commit()
    return {"message": "Promotion deleted successfully"}
