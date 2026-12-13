from datetime import date, datetime, time, timezone
from decimal import Decimal
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import (
    BaseModel, ConfigDict, Field, RootModel, ValidationInfo, field_validator, model_validator,
)

from app.models import STATUSES


Name = Annotated[str, Field(min_length=1, max_length=120)]
Phone = Annotated[str, Field(min_length=1, max_length=25)]
Text = Annotated[str, Field(min_length=1)]
Restaurant = Annotated[str, Field(min_length=1, max_length=150)]
Amount = Annotated[Decimal, Field(gt=0, max_digits=10, decimal_places=2)]
Distance = Annotated[Decimal, Field(ge=0, max_digits=6, decimal_places=2)]
OrderStatus = Literal[*STATUSES]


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
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    number: str
    status: OrderStatus
    created_at: datetime
    updated_at: datetime
    courier_assigned: bool
    delivery_accepted: bool
    food_ready: bool
    courier_arrived: bool


class OrderFilters(Input):
    status: list[OrderStatus] | None = None
    created_from: datetime | None = None
    created_to: datetime | None = None
    restaurant_name: Restaurant | None = None
    limit: int = Field(default=20, ge=1, le=100)
    offset: int = Field(default=0, ge=0)

    @field_validator("created_from", "created_to", mode="before")
    @classmethod
    def expand_date(cls, value: object, info: ValidationInfo) -> object:
        if isinstance(value, str) and len(value) == 10:
            day = date.fromisoformat(value)
            boundary = time.min if info.field_name == "created_from" else time.max
            return datetime.combine(day, boundary, timezone.utc)
        return value

    @field_validator("created_from", "created_to")
    @classmethod
    def set_timezone(cls, value: datetime | None) -> datetime | None:
        if value is not None and value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value

    @model_validator(mode="after")
    def check_date_range(self) -> Self:
        if self.created_from is not None and self.created_to is not None:
            if self.created_from > self.created_to:
                raise ValueError("created_from должна быть не позже created_to")
        return self


class OrderListOut(BaseModel):
    items: list[OrderOut]
    total: int


class OrderActionsOut(RootModel[list[str]]):
    pass


class OrderHistoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    order_id: UUID
    action: str
    from_status: OrderStatus | None
    to_status: OrderStatus
    actor_role: str
    actor: str
    comment: str | None
    occurred_at: datetime


class ErrorOut(BaseModel):
    error: str
    detail: str


class HealthOut(BaseModel):
    status: Literal["ok"] = "ok"
    db: Literal["ok"] = "ok"
