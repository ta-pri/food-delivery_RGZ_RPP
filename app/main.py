from typing import Annotated
from uuid import UUID

from fastapi import FastAPI, Header, Query
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import func, select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from starlette.exceptions import HTTPException

from app.db import engine
from app.models import Order, OrderHistory
from app.schemas import (
    ActionData,
    ErrorOut,
    HealthOut,
    OrderActionsOut,
    OrderData,
    OrderFilters,
    OrderHistoryOut,
    OrderListOut,
    OrderOut,
)
from app.states import STATES, ActionError

app = FastAPI(title="Доставка еды", responses={422: {"model": ErrorOut}})


def errors(*codes):
    return {code: {"model": ErrorOut} for code in codes}


def error(status, code, detail, headers=None):
    payload = ErrorOut(error=code, detail=detail)
    return JSONResponse(payload.model_dump(), status_code=status, headers=headers)


@app.exception_handler(ActionError)
async def action_error(request, exc):
    return error(exc.status, exc.code, str(exc))


@app.exception_handler(RequestValidationError)
async def invalid_data(request, exc):
    problem = exc.errors()[0]
    field = ".".join(map(str, problem["loc"]))
    return error(422, "invalid_data", f"{field}: {problem['msg']}")


@app.exception_handler(HTTPException)
async def http_error(request, exc):
    return error(exc.status_code, "http_error", str(exc.detail), headers=exc.headers)


@app.exception_handler(Exception)
async def unexpected_error(request, exc):
    return error(500, "internal_error", "Внутренняя ошибка сервера")


def get_order_or_404(db: Session, order_id: UUID, lock=False) -> Order:
    order = db.get(Order, order_id, with_for_update=lock)
    if order is None:
        raise ActionError(404, "not_found", "Заказ не найден")
    return order


def save(db, order, action, previous, role, actor, comment=None):
    db.flush()
    db.add(OrderHistory(
        order_id=order.id, action=action, from_status=previous, to_status=order.status,
        actor_role=role, actor=actor.strip(), comment=comment,
    ))
    db.flush()
    return OrderOut.model_validate(order)


@app.post("/api/v1/orders", status_code=201, responses=errors(403))
def create_order(data: OrderData, x_role: str = Header(pattern="^[a-z]+$"),
                 x_actor: str = Header(max_length=120, pattern=r"\S")) -> OrderOut:
    if x_role != "client":
        raise ActionError(403, "forbidden", "Заказ создаёт клиент")
    with Session(engine) as db, db.begin():
        order = Order(**data.model_dump())
        db.add(order)
        return save(db, order, "create", None, x_role, x_actor)


@app.post("/api/v1/orders/{order_id}/actions/{action}", responses=errors(403, 404, 409))
def execute(
    order_id: UUID,
    action: str,
    data: ActionData | None = None,
    x_role: str = Header(pattern="^[a-z]+$"),
    x_actor: str = Header(max_length=120, pattern=r"\S"),
) -> OrderOut:
    data = data or ActionData()
    with Session(engine) as db, db.begin():
        # одновременные действия курьера и системы обрабатываются по очереди
        order = get_order_or_404(db, order_id, lock=True)

        previous = order.status
        state = STATES[previous]()
        state.apply(order, action, x_role)
        fields = data.model_dump(exclude_unset=True, exclude={"comment"})
        if fields and action != "submit":
            raise ActionError(422, "invalid_data", "Изменять заказ можно только при submit")
        if action == "submit":
            for name, value in fields.items():
                setattr(order, name, value)
            for name in OrderData.model_fields:
                value = getattr(order, name)
                if value is None or (isinstance(value, str) and not value.strip()):
                    raise ActionError(422, "invalid_data", f"Заполните поле {name}")

        return save(db, order, action, previous, x_role, x_actor, data.comment)


@app.get("/api/v1/orders")
def list_orders(filters: Annotated[OrderFilters, Query()]) -> OrderListOut:
    conditions = []
    if filters.status:
        conditions.append(Order.status.in_(filters.status))
    if filters.created_from is not None:
        conditions.append(Order.created_at >= filters.created_from)
    if filters.created_to is not None:
        conditions.append(Order.created_at <= filters.created_to)
    if filters.restaurant_name is not None:
        conditions.append(Order.restaurant_name == filters.restaurant_name)

    count = select(func.count()).select_from(Order).where(*conditions)
    page = (
        select(Order)
        .where(*conditions)
        .order_by(Order.created_at.desc(), Order.id.desc())
        .limit(filters.limit)
        .offset(filters.offset)
    )
    with Session(engine) as db:
        # страница и общее число заказов читаются из одного снимка данных
        db.connection(execution_options={"isolation_level": "REPEATABLE READ"})
        total = db.execute(count).scalar_one()
        items = [OrderOut.model_validate(order) for order in db.scalars(page)]
        return OrderListOut(items=items, total=total)


@app.get("/api/v1/orders/{order_id}", responses=errors(404))
def read_order(order_id: UUID) -> OrderOut:
    with Session(engine) as db:
        return OrderOut.model_validate(get_order_or_404(db, order_id))


@app.get("/api/v1/orders/{order_id}/actions", responses=errors(404))
def list_actions(
    order_id: UUID, x_role: Annotated[str, Header(pattern="^[a-z]+$")]
) -> OrderActionsOut:
    with Session(engine) as db:
        order = get_order_or_404(db, order_id)
        state = STATES[order.status]()
        return OrderActionsOut([
            action for action, (role, _) in state.actions.items() if role == x_role
        ])


@app.get("/api/v1/orders/{order_id}/history", responses=errors(404))
def read_history(order_id: UUID) -> list[OrderHistoryOut]:
    with Session(engine) as db:
        get_order_or_404(db, order_id)
        query = (
            select(OrderHistory)
            .where(OrderHistory.order_id == order_id)
            .order_by(OrderHistory.id)
        )
        return [OrderHistoryOut.model_validate(entry) for entry in db.scalars(query)]


@app.get("/health", responses=errors(503))
def health() -> HealthOut:
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except SQLAlchemyError as exc:
        raise ActionError(503, "db_unavailable", "База данных недоступна") from exc
    return HealthOut()
