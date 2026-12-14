from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)
URL = "/api/v1/orders"


def create(restaurant="Tokyo"):
    data = {
        "customer_name": "Лиза", "phone": "+79991234567", "address": "Кирова, 10",
        "restaurant_name": restaurant, "items": "Роллы", "amount": 500, "distance_km": 10,
    }
    response = client.post(URL, json=data, headers={"X-Role": "client", "X-Actor": "Liza"})
    assert response.status_code == 201, response.text
    return response.json()


def act(order_id, action, role, **data):
    headers = {"X-Role": role, "X-Actor": "Tester"}
    return client.post(f"{URL}/{order_id}/actions/{action}", headers=headers, json=data)


def check_error(response, status, code):
    assert response.status_code == status, response.text
    body = response.json()
    assert body["error"] == code and body["detail"]


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "db": "ok"}


def test_create():
    order = create()
    assert order["status"] == "draft"
    assert order["food_ready"] is False
    assert order["number"].startswith("ORD-")
    assert client.get(f"{URL}/{order['id']}").json()["id"] == order["id"]


def test_submit_and_history():
    order_id = create()["id"]
    response = act(order_id, "submit", "client", comment="Отправлен")
    assert response.status_code == 200
    assert response.json()["status"] == "checking"
    history = client.get(f"{URL}/{order_id}/history").json()
    assert [row["action"] for row in history] == ["create", "submit"]
    assert history[0]["from_status"] is None
    assert history[1]["from_status"] == "draft"
    assert history[1]["to_status"] == "checking"
    assert history[1]["comment"] == "Отправлен"


def test_invalid_action():
    order_id = create()["id"]
    check_error(act(order_id, "deliver", "courier"), 409, "invalid_action")


def test_wrong_role():
    order_id = create()["id"]
    check_error(act(order_id, "submit", "support"), 403, "forbidden")


def test_missing_order():
    check_error(client.get(f"{URL}/{uuid4()}"), 404, "not_found")


def test_invalid_input():
    check_error(client.get(URL, params={"limit": 101}), 422, "invalid_data")


def test_actions_and_conditions():
    order_id = create()["id"]
    assert act(order_id, "submit", "client").status_code == 200
    actions = client.get(f"{URL}/{order_id}/actions", headers={"X-Role": "system"})
    assert set(actions.json()) == {"validate", "revise", "reject"}
    # При сумме 500 руб. возврат по причине недостаточной суммы запрещён.
    check_error(act(order_id, "revise", "system"), 422, "condition_failed")
    assert client.get(f"{URL}/{order_id}").json()["status"] == "checking"
    assert len(client.get(f"{URL}/{order_id}/history").json()) == 2


def test_rollback():
    order_id = create()["id"]
    # При отмене менять сумму нельзя. Изменение статуса должно откатиться.
    check_error(act(order_id, "cancel", "client", amount=900), 422, "invalid_data")
    assert client.get(f"{URL}/{order_id}").json()["status"] == "draft"
    assert len(client.get(f"{URL}/{order_id}/history").json()) == 1


def test_filters():
    restaurant = str(uuid4())
    first = create(restaurant)
    second = create(restaurant)
    assert act(second["id"], "submit", "client").status_code == 200
    params = {"restaurant_name": restaurant, "status": ["draft", "checking"],
              "created_from": first["created_at"][:10], "created_to": second["created_at"][:10],
              "limit": 1, "offset": 1}
    page = client.get(URL, params=params).json()
    assert page["total"] == 2 and len(page["items"]) == 1
    assert page["items"][0]["id"] == first["id"]


@pytest.mark.parametrize("first,last", [("food_ready", "arrive"), ("arrive", "food_ready")])
def test_delivery(first, last):
    order_id = create()["id"]
    steps = [("submit", "client"), ("validate", "system"), ("approve", "support"),
             ("confirm", "restaurant"), ("assign_courier", "system"), ("accept_delivery", "courier")]
    for action, role in steps:
        result = act(order_id, action, role)
        assert result.status_code == 200, result.text

    roles = {"food_ready": "system", "arrive": "courier"}
    assert act(order_id, first, roles[first]).json()["status"] == "preparing"
    ready = act(order_id, last, roles[last]).json()
    assert ready["status"] == "ready_for_pickup"
    assert ready["food_ready"] and ready["courier_arrived"]
    assert act(order_id, "pickup", "courier").json()["status"] == "delivering"
    assert act(order_id, "deliver", "courier").json()["status"] == "delivered"
