import json

from .utils import date_iso, f, iso


def user_resource(user) -> dict:
    return {
        "id": user.id,
        "name": user.name,
        "email": user.email,
        "role": user.role,
        "created_at": iso(user.created_at),
    }


def outlet_resource(outlet) -> dict:
    return {
        "id": outlet.id,
        "code": outlet.code,
        "name": outlet.name,
        "city": outlet.city,
    }


def product_resource(product, stock=None, sold_quantity: int = 0, totals=None) -> dict:
    if stock is not None:
        outlet_id, stock_id = stock.outlet_id, stock.id
        quantity, minimum = f(stock.quantity), f(stock.min_quantity)
    else:
        outlet_id, stock_id = None, None
        quantity, minimum = (f(totals[0]), f(totals[1])) if totals is not None else (0.0, 0.0)
    return {
        "id": product.id,
        "sku": product.sku,
        "name": product.name,
        "category": product.category,
        "unit": product.unit,
        "sell_price": f(product.sell_price),
        "buy_price": f(product.buy_price),
        "supplier_name": product.supplier_name,
        "supplier_phone": product.supplier_phone,
        "is_active": bool(product.is_active),
        "sold_quantity": int(sold_quantity or 0),
        "outlet_id": outlet_id,
        "stock_id": stock_id,
        "stock": quantity,
        "min_stock": minimum,
        "created_at": iso(product.created_at),
        "updated_at": iso(product.updated_at),
    }


def stock_resource(stock, include_relations: bool = True) -> dict:
    data = {
        "id": stock.id,
        "outlet_id": stock.outlet_id,
        "product_id": stock.product_id,
    }
    if include_relations:
        if stock.outlet:
            data["outlet"] = {"id": stock.outlet.id, "code": stock.outlet.code, "name": stock.outlet.name}
        if stock.product:
            data["product"] = {
                "id": stock.product.id,
                "name": stock.product.name,
                "sku": stock.product.sku,
                "unit": stock.product.unit,
            }
    data.update(
        {
            "quantity": f(stock.quantity),
            "min_quantity": f(stock.min_quantity),
            "is_low": stock.is_low(),
            "updated_at": iso(stock.updated_at),
        }
    )
    return data


def movement_resource(movement, include_relations: bool = True) -> dict:
    data = {
        "id": movement.id,
        "outlet_id": movement.outlet_id,
        "product_id": movement.product_id,
        "type": movement.type,
        "quantity": f(movement.quantity),
        "reference": movement.reference,
        "note": movement.note,
        "occurred_at": iso(movement.occurred_at),
    }
    if include_relations:
        if movement.outlet:
            data["outlet"] = {
                "id": movement.outlet.id,
                "code": movement.outlet.code,
                "name": movement.outlet.name,
            }
        if movement.product:
            data["product"] = {
                "id": movement.product.id,
                "name": movement.product.name,
                "unit": movement.product.unit,
            }
    return data


def notification_resource(notification, is_read: bool = False) -> dict:
    data = {}
    if notification.data:
        try:
            data = json.loads(notification.data)
        except (TypeError, ValueError):
            data = {}
    return {
        "id": notification.id,
        "type": notification.type,
        "title": notification.title,
        "body": notification.body,
        "data": data,
        "target_type": notification.target_type,
        "target_user_id": notification.target_user_id,
        "outlet_id": notification.outlet_id,
        "product_id": notification.product_id,
        "created_by": notification.created_by,
        "is_read": is_read,
        "created_at": iso(notification.created_at),
    }

def push_device_resource(device) -> dict:
    return {
        "id": device.id,
        "user_id": device.user_id,
        "user_name": device.user.name if device.user else None,
        "user_email": device.user.email if device.user else None,
        "platform": device.platform,
        "device_name": device.device_name,
        "last_seen_at": iso(device.last_seen_at),
        "created_at": iso(device.created_at),
    }

def transaction_resource(transaction, include_items: bool = True) -> dict:
    data = {
        "id": transaction.id,
        "receipt_number": transaction.receipt_number,
        "outlet_id": transaction.outlet_id,
        "outlet": {
            "id": transaction.outlet.id,
            "code": transaction.outlet.code,
            "name": transaction.outlet.name,
        }
        if transaction.outlet
        else None,
        "occurred_at": iso(transaction.occurred_at),
        "business_date": date_iso(transaction.business_date),
        "hour": transaction.hour,
        "payment_method": transaction.payment_method,
        "uses_loyalty_card": bool(transaction.uses_loyalty_card),
        "net_sales": f(transaction.net_sales),
        "tax": f(transaction.tax),
        "total_amount": f(transaction.total_amount),
        "total_items": transaction.total_items,
        "source": transaction.source,
        "note": transaction.note,
    }
    if include_items:
        data["items"] = [
            {
                "id": item.id,
                "product_id": item.product_id,
                "product_name": item.product.name if item.product else None,
                "quantity": item.quantity,
                "line_revenue": f(item.line_revenue),
            }
            for item in transaction.items
        ]
    data["created_at"] = iso(transaction.created_at)
    return data
