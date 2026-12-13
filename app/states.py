class ActionError(Exception):
    def __init__(self, status, code, detail):
        super().__init__(detail)
        self.status = status
        self.code = code


def require(condition):
    if not condition:
        raise ActionError(422, "condition_failed", "Условие перехода не выполнено")


class State:
    # действие: (роль, следующий статус)
    actions = {}

    def apply(self, order, action, role):
        if action not in self.actions:
            raise ActionError(409, "invalid_action", "Действие недоступно в этом состоянии")
        allowed_role, target = self.actions[action]
        if role != allowed_role:
            raise ActionError(403, "forbidden", "Недостаточно прав")
        order.status = self.transition(order, action, target)

    def transition(self, order, action, target):
        return target


class Draft(State):
    actions = {"submit": ("client", "checking"), "cancel": ("client", "cancelled")}


class Checking(State):
    actions = {
        "revise": ("system", "draft"),
        "reject": ("system", "rejected"),
        "validate": ("system", "on_review"),
        "cancel": ("client", "cancelled"),
    }

    def transition(self, order, action, target):
        if action == "revise":
            require(order.amount < 500)
        elif action == "reject":
            require(order.amount >= 500 and order.distance_km > 10)
        elif action == "validate":
            require(order.amount >= 500 and order.distance_km <= 10)
        return target


class OnReview(State):
    actions = {
        "approve": ("support", "awaiting_confirmation"),
        "revise": ("support", "draft"),
        "cancel": ("client", "cancelled"),
    }


class AwaitingConfirmation(State):
    actions = {
        "confirm": ("restaurant", "preparing"),
        "reject": ("restaurant", "rejected"),
        "timeout": ("system", "expired"),
        "cancel": ("client", "cancelled"),
    }


class Preparing(State):
    actions = {
        "assign_courier": ("system", "preparing"),
        "accept_delivery": ("courier", "preparing"),
        "food_ready": ("system", "preparing"),
        "arrive": ("courier", "preparing"),
    }

    def transition(self, order, action, target):
        if action == "assign_courier":
            require(not order.courier_assigned)
            order.courier_assigned = True
        elif action == "accept_delivery":
            require(order.courier_assigned and not order.delivery_accepted)
            order.delivery_accepted = True
        elif action == "food_ready":
            require(not order.food_ready)
            order.food_ready = True
        elif action == "arrive":
            require(order.delivery_accepted and not order.courier_arrived)
            order.courier_arrived = True

        if order.food_ready and order.courier_arrived:
            return "ready_for_pickup"
        return target


class ReadyForPickup(State):
    actions = {"pickup": ("courier", "delivering")}


class Delivering(State):
    actions = {"deliver": ("courier", "delivered")}


class Delivered(State):
    pass


class Rejected(State):
    pass


class Cancelled(State):
    pass


class Expired(State):
    pass


STATES = {
    "draft": Draft, "checking": Checking, "on_review": OnReview,
    "awaiting_confirmation": AwaitingConfirmation, "preparing": Preparing,
    "ready_for_pickup": ReadyForPickup, "delivering": Delivering,
    "delivered": Delivered, "rejected": Rejected, "cancelled": Cancelled,
    "expired": Expired,
}
