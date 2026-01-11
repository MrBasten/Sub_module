from typing import Optional

from pydantic import BaseModel, ConfigDict


class PlanCreate(BaseModel):
    name: str
    price: float
    description: Optional[str] = None

class PlanUpdate(BaseModel):
    name: Optional[str] = None
    price: Optional[float] = None
    description: Optional[str] = None

class PlanOut(BaseModel):
    id: int
    name: str
    price: float
    description: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)
