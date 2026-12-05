import json

from ..extensions import db
from ..models import Notification, PushDevice
from ..utils import utcnow
from .fcm import FcmClient

_RANK = {"safe": 0, "low": 1, "out": 2}


def _bucket(quantity, minimum):
    if quantity <= 0:
        return "out"
    if quantity <= minimum:
        return "low"
    return "safe"


def _quantity(value):
    return f"{float(value):.2f}".rstrip("0").rstrip(".")


def _clip(value, limit):
    return value[:limit]


class NotificationService:
    """Builds notification records and delivers them through FCM.

    Delivery is best effort: a notification is always persisted, while a
    missing or failing FCM configuration never breaks the stock operation that
    triggered it.
    """

    def __init__(self, sender=None):
        self.sender = sender or FcmClient()

    def queue_stock_transition(self, stock, previous_quantity, previous_minimum):
        product = stock.product
        outlet = stock.outlet
        if product is None or product.deleted_at is not None:
            return None

        previous = _bucket(float(previous_quantity), float(previous_minimum))
        current = _bucket(float(stock.quantity), float(stock.min_quantity))
        if _RANK[current] <= _RANK[previous]:
            return None

        outlet_name = outlet.name if outlet is not None else "Outlet"
        quantity = _quantity(stock.quantity)
        minimum = _quantity(stock.min_quantity)
        if current == "out":
            type_ = Notification.TYPE_OUT_OF_STOCK
            title = _clip(f"Stok habis: {product.name}", 120)
            body = _clip(
                f"{outlet_name}: stok habis ({quantity} {product.unit}).", 500
            )
        else:
            type_ = Notification.TYPE_LOW_STOCK
            title = _clip(f"Stok menipis: {product.name}", 120)
            body = _clip(
                f"{outlet_name}: tersisa {quantity} {product.unit} "
                f"(batas minimum {minimum}).",
                500,
            )

        notification = Notification(
            type=type_,
            title=title,
            body=body,
            target_type=Notification.TARGET_ALL,
            outlet_id=stock.outlet_id,
            product_id=stock.product_id,
            created_at=utcnow(),
            updated_at=utcnow(),
        )
        db.session.add(notification)
        db.session.flush()

        data = {
            "type": type_,
            "notification_id": str(notification.id),
            "outlet_id": str(stock.outlet_id),
            "product_id": str(stock.product_id),
            "stock_id": str(stock.id),
            "quantity": quantity,
            "min_quantity": minimum,
        }
        notification.data = json.dumps(data)
        db.session.info.setdefault("stock_notifications", []).append(
            {"title": title, "body": body, "data": data}
        )
        return notification

    def dispatch_stock(self, pending, session=None):
        if not pending:
            return
        session = session or db.session
        tokens = [device.token for device in session.query(PushDevice).all()]
        if not tokens:
            return

        invalid = []
        for item in pending:
            _sent, _failed, bad = self.sender.send_many(
                tokens, item["title"], item["body"], item["data"]
            )
            invalid.extend(bad)
        self._delete_invalid(invalid, session)

    def send_custom(self, notification, devices):
        tokens = [device.token for device in devices]
        data = {
            "type": Notification.TYPE_CUSTOM,
            "notification_id": str(notification.id),
        }
        sent, failed, invalid = self.sender.send_many(
            tokens, notification.title, notification.body, data
        )
        self._delete_invalid(invalid, db.session)
        return {
            "targeted": len(tokens),
            "sent": sent,
            "failed": failed,
            "configured": bool(self.sender.configured),
        }

    @staticmethod
    def _delete_invalid(tokens, session):
        tokens = list(dict.fromkeys(tokens))
        if not tokens:
            return
        session.query(PushDevice).filter(PushDevice.token.in_(tokens)).delete(
            synchronize_session=False
        )
        session.commit()
