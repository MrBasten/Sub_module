from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict


class PromotionCreate(BaseModel):
    code: str
    discount_percent: int
    start_date: datetime
    end_date: datetime
    description: Optional[str] = None

class PromotionUpdate(BaseModel):
    code: Optional[str] = None
    discount_percent: Optional[int] = None
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    description: Optional[str] = None

class PromotionOut(BaseModel):
    id: int
    code: str
    discount_percent: int
    start_date: datetime
    end_date: datetime
    description: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)
