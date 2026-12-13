from types import SimpleNamespace

from app.states import STATES, ActionError


def check(status, role, action, expected, **fields):
    order = SimpleNamespace(status=status, **fields)
    try:
        STATES[status]().apply(order, action, role)
        result = order.status
    except ActionError as exc:
        result = exc.status
    assert result == expected, (status, action, result, expected)


check("draft", "client", "submit", "checking")
check("checking", "system", "validate", "on_review", amount=500, distance_km=10)
check("checking", "system", "revise", "draft", amount=499, distance_km=11)
check("checking", "system", "reject", "rejected", amount=500, distance_km=11)
check("on_review", "support", "approve", "awaiting_confirmation")
check("on_review", "support", "revise", "draft")
check("awaiting_confirmation", "restaurant", "confirm", "preparing")
check("awaiting_confirmation", "restaurant", "reject", "rejected")
check("awaiting_confirmation", "system", "timeout", "expired")
check("ready_for_pickup", "courier", "pickup", "delivering")
check("delivering", "courier", "deliver", "delivered")

for status in ("draft", "checking", "on_review", "awaiting_confirmation"):
    check(status, "client", "cancel", "cancelled")

for last in ("arrive", "food_ready"):
    order = SimpleNamespace(status="preparing", courier_assigned=False,
                            delivery_accepted=False, food_ready=False, courier_arrived=False)
    first = "food_ready" if last == "arrive" else "arrive"
    for action in ("assign_courier", "accept_delivery", first, last):
        role = "system" if action in ("assign_courier", "food_ready") else "courier"
        STATES[order.status]().apply(order, action, role)
        assert order.status == ("ready_for_pickup" if action == last else "preparing")
    assert order.food_ready and order.courier_arrived

print("OK: 21 transitions, including both parallel branch orders")
for status in ("delivered", "rejected", "expired", "cancelled"):
    assert not STATES[status].actions
check("preparing", "restaurant", "food_ready", 403)
check("preparing", "client", "cancel", 409)
check("checking", "system", "validate", 422, amount=499, distance_km=5)
check("preparing", "courier", "arrive", 422, delivery_accepted=False)
check("preparing", "system", "food_ready", 422, food_ready=True)
print("OK: terminal states, 403, 409, 422")
