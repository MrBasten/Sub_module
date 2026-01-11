from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict


class SubscriptionCreate(BaseModel):
    plan_id: int
    promotion_code: Optional[str] = None

class SubscriptionOut(BaseModel):
    id: int
    user_id: int
    plan_id: int
    status: str
    start_date: datetime
    end_date: Optional[datetime] = None
    promotion_code: Optional[str] = None
    auto_renew_enabled: Optional[bool] = None
    retry_count: Optional[int] = None

    model_config = ConfigDict(from_attributes=True)

class TransactionOut(BaseModel):
    id: int
    subscription_id: int
    amount_cents: int
    kind: Optional[str] = None
    status: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
