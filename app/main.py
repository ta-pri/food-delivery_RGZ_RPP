from uuid import UUID

from fastapi import FastAPI, Header
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from starlette.exceptions import HTTPException

from app.db import engine
from app.models import Order, OrderHistory
from app.schemas import ActionData, OrderData, OrderOut
from app.states import STATES, ActionError

app = FastAPI(title="Доставка еды")


def error(status, code, detail):
    return JSONResponse({"error": code, "detail": detail}, status_code=status)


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
    return error(exc.status_code, "http_error", str(exc.detail))


@app.exception_handler(Exception)
async def unexpected_error(request, exc):
    return error(500, "internal_error", "Внутренняя ошибка сервера")


def save(db, order, action, previous, role, actor, comment=None):
    db.flush()
    db.add(OrderHistory(
        order_id=order.id, action=action, from_status=previous, to_status=order.status,
        actor_role=role, actor=actor.strip(), comment=comment,
    ))
    db.flush()
    return OrderOut.model_validate(order, from_attributes=True)


@app.post("/api/v1/orders", status_code=201)
def create_order(data: OrderData, x_role: str = Header(pattern="^[a-z]+$"),
                 x_actor: str = Header(max_length=120, pattern=r"\S")) -> OrderOut:
    if x_role != "client":
        raise ActionError(403, "forbidden", "Заказ создаёт клиент")
    with Session(engine) as db, db.begin():
        order = Order(**data.model_dump())
        db.add(order)
        return save(db, order, "create", None, x_role, x_actor)


@app.post("/api/v1/orders/{order_id}/actions/{action}")
def execute(order_id: UUID, action: str, data: ActionData,
            x_role: str = Header(pattern="^[a-z]+$"),
            x_actor: str = Header(max_length=120, pattern=r"\S")) -> OrderOut:
    with Session(engine) as db, db.begin():
        # Одновременные действия курьера и системы обрабатываются по очереди.
        order = db.get(Order, order_id, with_for_update=True)
        if order is None:
            raise ActionError(404, "not_found", "Заказ не найден")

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
