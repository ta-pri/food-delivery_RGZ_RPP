from datetime import datetime
from decimal import Decimal
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


Name = Annotated[str, Field(min_length=1, max_length=120)]
Phone = Annotated[str, Field(min_length=1, max_length=25)]
Text = Annotated[str, Field(min_length=1)]
Restaurant = Annotated[str, Field(min_length=1, max_length=150)]
Amount = Annotated[Decimal, Field(gt=0, max_digits=10, decimal_places=2)]
Distance = Annotated[Decimal, Field(ge=0, max_digits=6, decimal_places=2)]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class OrderData(Input):
    customer_name: Name
    phone: Phone
    address: Text
    restaurant_name: Restaurant
    items: Text
    amount: Amount
    distance_km: Distance


class ActionData(Input):
    comment: str | None = None
    customer_name: Name | None = None
    phone: Phone | None = None
    address: Text | None = None
    restaurant_name: Restaurant | None = None
    items: Text | None = None
    amount: Amount | None = None
    distance_km: Distance | None = None


class OrderOut(OrderData):
    id: UUID
    number: str
    status: str
    created_at: datetime
    updated_at: datetime
    courier_assigned: bool
    delivery_accepted: bool
    food_ready: bool
    courier_arrived: bool
