from uuid import uuid4

from sqlalchemy import (
    UUID, BigInteger, Boolean, CheckConstraint, Column, DateTime,
    ForeignKey, Identity, Numeric, Sequence, String, Text, false, func,
)
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass


STATUSES = (
    "draft", "checking", "on_review", "awaiting_confirmation", "preparing",
    "ready_for_pickup", "delivering", "delivered", "rejected", "cancelled", "expired",
)


order_seq = Sequence("order_number_seq", metadata=Base.metadata)


class Order(Base):
    __tablename__ = "orders"

    id = Column(UUID, primary_key=True, default=uuid4)
    number = Column(
        String(32), nullable=False, unique=True,
        server_default=func.concat("ORD-", order_seq.next_value()),
    )
    status = Column(String(32), nullable=False, server_default="draft", index=True)
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at = Column(DateTime(timezone=True), nullable=False,
                        server_default=func.now(), onupdate=func.now())

    customer_name = Column(String(120), nullable=False)
    phone = Column(String(25), nullable=False)
    address = Column(Text, nullable=False)
    restaurant_name = Column(String(150), nullable=False)
    items = Column(Text, nullable=False)
    amount = Column(Numeric(10, 2), nullable=False)
    distance_km = Column(Numeric(6, 2), nullable=False)

    courier_assigned = Column(Boolean, nullable=False, server_default=false())
    delivery_accepted = Column(Boolean, nullable=False, server_default=false())
    food_ready = Column(Boolean, nullable=False, server_default=false())
    courier_arrived = Column(Boolean, nullable=False, server_default=false())

    __table_args__ = (
        CheckConstraint(status.in_(STATUSES), name="ck_order_status"),
        CheckConstraint("amount > 0 AND amount <> 'NaN'", name="ck_order_amount"),
        CheckConstraint("distance_km >= 0 AND distance_km <> 'NaN'", name="ck_order_distance"),
    )


class OrderHistory(Base):
    __tablename__ = "order_history"

    id = Column(BigInteger, Identity(), primary_key=True)
    order_id = Column(UUID, ForeignKey("orders.id"), nullable=False, index=True)
    action = Column(String(40), nullable=False)
    from_status = Column(String(32), nullable=True)
    to_status = Column(String(32), nullable=False)
    actor_role = Column(String(30), nullable=False)
    actor = Column(String(120), nullable=False)
    comment = Column(Text)
    occurred_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())

    __table_args__ = (
        CheckConstraint(from_status.in_(STATUSES), name="ck_history_from"),
        CheckConstraint(to_status.in_(STATUSES), name="ck_history_to"),
        CheckConstraint(
            "(action = 'create' AND from_status IS NULL AND to_status = 'draft') "
            "OR (action <> 'create' AND from_status IS NOT NULL)",
            name="ck_creation",
        ),
    )
