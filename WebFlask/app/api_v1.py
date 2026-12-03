import json
import re
import secrets
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP

from flask import Blueprint, g, jsonify, request
from sqlalchemy import func, or_
from sqlalchemy.orm import joinedload, selectinload

from .auth import abilities_required, admin_required, hash_token, token_required
from .extensions import db
from .models import (
    Outlet,
    PersonalAccessToken,
    Product,
    Stock,
    StockMovement,
    Transaction,
    TransactionItem,
    User,
)
from .serializers import (
    movement_resource,
    outlet_resource,
    product_resource,
    stock_resource,
    transaction_resource,
    user_resource,
)
from .services.dashboard_stats import DashboardStats
from .services.ml_client import MlClient, MlUnavailable
from .services.sales_recorder import SalesRecorder
from .services.stock_ledger import StockLedger
from .utils import f, paginate_response, validation_error

api_v1 = Blueprint("api_v1", __name__, url_prefix="/api/v1")


def _body() -> dict:
    return request.get_json(silent=True) or {}


def _round(value, places=2):
    quant = Decimal(1).scaleb(-places)
    return float(Decimal(str(value)).quantize(quant, rounding=ROUND_HALF_UP))


def _default_outlet_id():
    row = db.session.query(Outlet.id).order_by(Outlet.id).first()
    return row[0] if row else None


def _outlet_or_default(outlet_id):
    if outlet_id:
        return db.session.get(Outlet, int(outlet_id))
    return db.session.query(Outlet).order_by(Outlet.id).first()


def _product_stock(product_id, outlet_id):
    if not outlet_id:
        return None
    stock = db.session.query(Stock).filter(
        Stock.outlet_id == int(outlet_id), Stock.product_id == product_id
    ).first()
    if stock is None:
        outlet = db.session.get(Outlet, int(outlet_id))
        product = db.session.get(Product, product_id)
        if outlet and product:
            stock = StockLedger().stock_row(outlet, product)
            db.session.commit()
    return stock


def _parse_datetime(value):
    if not value:
        return None
    return datetime.fromisoformat(str(value).replace("Z", "+00:00")).replace(tzinfo=None)


@api_v1.get("/health")
def health():
    db.session.execute(db.text("select 1"))
    return jsonify(
        {
            "status": "ok",
            "database": db.session.get_bind().url.database,
            "time": datetime.utcnow().replace(microsecond=0).isoformat() + "+00:00",
        }
    )


@api_v1.post("/auth/login")
def login():
    data = _body()
    errors = {}
    email = str(data.get("email") or "").strip()
    password = str(data.get("password") or "")
    if not email or not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
        errors["email"] = ["The email field must be a valid email address."]
    if not password:
        errors["password"] = ["The password field is required."]
    if errors:
        return validation_error(errors)
    if len(email) > 255:
        return validation_error({"email": ["The email field must not be greater than 255 characters."]})

    user = db.session.query(User).filter(User.email == email).first()
    if user is None or not user.verify_password(password):
        return validation_error({"email": ["Email atau password salah."]})
    if data.get("client") == "mobile" and user.is_admin():
        return jsonify({"message": "Akun admin hanya dapat masuk melalui dashboard web."}), 403

    plain = secrets.token_hex(20)
    now = datetime.utcnow()
    token = PersonalAccessToken(
        tokenable_type="App\\Models\\User",
        tokenable_id=user.id,
        name=str(data.get("device_name") or "mobile")[:64],
        token=hash_token(plain),
        abilities=json.dumps(["read", "write"]),
        created_at=now,
        updated_at=now,
    )
    db.session.add(token)
    db.session.commit()
    return jsonify(
        {
            "token": f"{token.id}|{plain}",
            "token_type": "Bearer",
            "user": user_resource(user),
        }
    )


@api_v1.get("/auth/me")
@token_required
def me():
    return jsonify({"data": user_resource(g.current_user)})


@api_v1.post("/auth/logout")
@token_required
def logout():
    db.session.delete(g.current_token)
    db.session.commit()
    return jsonify({"message": "Logout berhasil."})


@api_v1.get("/outlets")
@token_required
@abilities_required("read")
def outlets_index():
    outlets = db.session.query(Outlet).order_by(Outlet.code).all()
    return jsonify({"data": [outlet_resource(outlet) for outlet in outlets]})


@api_v1.get("/outlets/<int:outlet_id>")
@token_required
@abilities_required("read")
def outlets_show(outlet_id):
    outlet = db.session.get(Outlet, outlet_id)
    if outlet is None:
        return jsonify({"message": "Not Found"}), 404
    return jsonify({"data": outlet_resource(outlet)})


@api_v1.get("/products")
@token_required
@abilities_required("read")
def products_index():
    outlet_id = request.args.get("outlet_id", type=int) or _default_outlet_id()
    sold = func.coalesce(func.sum(TransactionItem.quantity), 0).label("sold_quantity")
    query = (
        db.session.query(Product, sold)
        .outerjoin(TransactionItem, TransactionItem.product_id == Product.id)
        .filter(Product.deleted_at.is_(None))
    )
    search = (request.args.get("search") or "").strip()
    if search:
        query = query.filter(or_(Product.name.ilike(f"%{search}%"), Product.sku.ilike(f"%{search}%")))
    category = (request.args.get("category") or "").strip()
    if category:
        query = query.filter(Product.category == category)
    if "is_active" in request.args:
        query = query.filter(Product.is_active.is_(request.args.get("is_active", "0").lower() in {"1", "true", "on"}))
    query = query.group_by(Product.id).order_by(Product.name)
    per_page = min(max(request.args.get("per_page", type=int) or 50, 1), 100)
    page = request.args.get("page", type=int) or 1
    total = query.count()
    rows = query.offset((page - 1) * per_page).limit(per_page).all()
    data = [
        product_resource(product, _product_stock(product.id, outlet_id), sold_quantity)
        for product, sold_quantity in rows
    ]
    return jsonify(paginate_response(data, total, page, per_page))


@api_v1.get("/products/<int:product_id>")
@token_required
@abilities_required("read")
def products_show(product_id):
    product = db.session.get(Product, product_id)
    if product is None or product.deleted_at is not None:
        return jsonify({"message": "Not Found"}), 404
    outlet_id = request.args.get("outlet_id", type=int) or _default_outlet_id()
    sold = db.session.query(func.coalesce(func.sum(TransactionItem.quantity), 0)).filter(
        TransactionItem.product_id == product.id
    ).scalar()
    return jsonify({"data": product_resource(product, _product_stock(product.id, outlet_id), sold)})


def _product_payload(product=None):
    data = _body()
    errors = {}
    name = data.get("name", None)
    if product is None or "name" in data:
        if not isinstance(name, str) or not name.strip():
            errors["name"] = ["The name field is required."]
        elif len(name) > 255:
            errors["name"] = ["The name field must not be greater than 255 characters."]
        else:
            exists = db.session.query(Product.id).filter(Product.name == name).first()
            if exists and (product is None or exists[0] != product.id):
                errors["name"] = ["The name has already been taken."]
    sku = data.get("sku", None)
    if sku is not None and sku != "":
        if not isinstance(sku, str) or len(sku) > 32:
            errors["sku"] = ["The sku field must not be greater than 32 characters."]
        else:
            exists = db.session.query(Product.id).filter(Product.sku == sku).first()
            if exists and (product is None or exists[0] != product.id):
                errors["sku"] = ["The sku has already been taken."]
    if product is None or "unit" in data:
        unit = data.get("unit")
        if not isinstance(unit, str) or not unit:
            errors["unit"] = ["The unit field is required."]
        elif len(unit) > 16:
            errors["unit"] = ["The unit field must not be greater than 16 characters."]
    if product is None or "sell_price" in data:
        try:
            price = float(data.get("sell_price"))
            if price < 0 or price > 10000000:
                errors["sell_price"] = ["The sell price must be between 0 and 10000000."]
        except (TypeError, ValueError):
            errors["sell_price"] = ["The sell price field is required."]
    for field, limit in (("category", 48), ("supplier_name", 120), ("supplier_phone", 20)):
        if field in data and data[field] not in (None, ""):
            if not isinstance(data[field], str) or len(data[field]) > limit:
                errors[field] = [f"The {field} field must not be greater than {limit} characters."]
    if "supplier_phone" in data and data["supplier_phone"] not in (None, ""):
        if not re.match(r"^[0-9+\-\s()]{8,20}$", str(data["supplier_phone"])):
            errors["supplier_phone"] = ["The supplier phone format is invalid."]
    outlet_id = data.get("outlet_id")
    if outlet_id not in (None, ""):
        if not db.session.get(Outlet, int(outlet_id)):
            errors["outlet_id"] = ["The selected outlet id is invalid."]
    for field in ("stock", "min_stock"):
        if field in data and data[field] not in (None, ""):
            try:
                value = float(data[field])
                if value < 0 or value > 1000000:
                    errors[field] = [f"The {field} must be between 0 and 1000000."]
            except (TypeError, ValueError):
                errors[field] = [f"The {field} must be a number."]
    if errors:
        return None, errors
    return data, None


def _apply_stock(outlet, product, data, ledger):
    ledger.stock_row(outlet, product)
    if "stock" in data and data["stock"] not in (None, ""):
        current = db.session.query(func.coalesce(func.sum(StockMovement.quantity), 0)).filter(
            StockMovement.outlet_id == outlet.id, StockMovement.product_id == product.id
        ).scalar() or 0
        target = float(data["stock"])
        delta = target - float(current)
        if abs(delta) >= 0.005:
            ledger.record(outlet, product, "adjustment", delta, "product-form", "Penyesuaian stok dari form produk.")
    if "min_stock" in data and data["min_stock"] not in (None, ""):
        ledger.set_minimum(outlet, product, float(data["min_stock"]))


@api_v1.post("/products")
@token_required
@abilities_required("write")
@admin_required
def products_store():
    data, errors = _product_payload()
    if errors:
        return validation_error(errors)
    outlet = _outlet_or_default(data.get("outlet_id"))
    if outlet is None:
        return validation_error({"outlet_id": ["Belum ada outlet. Jalankan seeder terlebih dahulu."]})
    now = datetime.utcnow()
    product = Product(
        name=data["name"],
        sku=data.get("sku") or None,
        category=data.get("category") or None,
        unit=data["unit"],
        sell_price=data["sell_price"],
        buy_price=data.get("buy_price") or 0,
        supplier_name=(data.get("supplier_name") or "").strip() or None,
        supplier_phone=(data.get("supplier_phone") or "").strip() or None,
        is_active=bool(data.get("is_active", True)),
        created_at=now,
        updated_at=now,
    )
    db.session.add(product)
    db.session.flush()
    _apply_stock(outlet, product, data, StockLedger())
    db.session.commit()
    sold = 0
    return jsonify({"data": product_resource(product, _product_stock(product.id, outlet.id), sold)}), 201


@api_v1.patch("/products/<int:product_id>")
@token_required
@abilities_required("write")
@admin_required
def products_update(product_id):
    product = db.session.get(Product, product_id)
    if product is None or product.deleted_at is not None:
        return jsonify({"message": "Not Found"}), 404
    data, errors = _product_payload(product)
    if errors:
        return validation_error(errors)
    outlet = _outlet_or_default(data.get("outlet_id"))
    if outlet is None:
        return validation_error({"outlet_id": ["Belum ada outlet. Jalankan seeder terlebih dahulu."]})
    for field in ("name", "sku", "category", "unit", "sell_price", "buy_price", "supplier_name", "supplier_phone", "is_active"):
        if field in data:
            value = data[field]
            if field in ("sku", "category", "supplier_name", "supplier_phone"):
                value = (str(value).strip() or None) if value not in (None, "") else None
            if field == "is_active":
                value = bool(value)
            setattr(product, field, value)
    product.updated_at = datetime.utcnow()
    _apply_stock(outlet, product, data, StockLedger())
    db.session.commit()
    sold = db.session.query(func.coalesce(func.sum(TransactionItem.quantity), 0)).filter(
        TransactionItem.product_id == product.id
    ).scalar()
    return jsonify({"data": product_resource(product, _product_stock(product.id, outlet.id), sold)})


@api_v1.patch("/products/<int:product_id>/supplier")
@token_required
@abilities_required("write")
def products_update_supplier(product_id):
    product = db.session.get(Product, product_id)
    if product is None or product.deleted_at is not None:
        return jsonify({"message": "Not Found"}), 404
    data = _body()
    errors = {}
    if data.get("supplier_name") not in (None, "") and len(str(data["supplier_name"])) > 120:
        errors["supplier_name"] = ["The supplier name field must not be greater than 120 characters."]
    if data.get("supplier_phone") not in (None, ""):
        if not re.match(r"^[0-9+\-\s()]{8,20}$", str(data["supplier_phone"])):
            errors["supplier_phone"] = ["The supplier phone format is invalid."]
    if errors:
        return validation_error(errors)
    product.supplier_name = (str(data.get("supplier_name") or "").strip() or None) if data.get("supplier_name") not in (None, "") else None
    product.supplier_phone = (str(data.get("supplier_phone") or "").strip() or None) if data.get("supplier_phone") not in (None, "") else None
    product.updated_at = datetime.utcnow()
    db.session.commit()
    outlet_id = request.args.get("outlet_id", type=int) or _default_outlet_id()
    sold = db.session.query(func.coalesce(func.sum(TransactionItem.quantity), 0)).filter(
        TransactionItem.product_id == product.id
    ).scalar()
    return jsonify({"data": product_resource(product, _product_stock(product.id, outlet_id), sold)})


@api_v1.delete("/products/<int:product_id>")
@token_required
@abilities_required("write")
@admin_required
def products_destroy(product_id):
    product = db.session.get(Product, product_id)
    if product is None or product.deleted_at is not None:
        return jsonify({"message": "Not Found"}), 404
    product.deleted_at = datetime.utcnow()
    product.updated_at = datetime.utcnow()
    db.session.commit()
    return jsonify({"message": "Produk dihapus."})


@api_v1.get("/stocks")
@token_required
@abilities_required("read")
def stocks_index():
    query = (
        db.session.query(Stock)
        .join(Product, Product.id == Stock.product_id)
        .filter(Product.deleted_at.is_(None))
        .options(joinedload(Stock.outlet), joinedload(Stock.product))
    )
    outlet_id = request.args.get("outlet_id", type=int)
    if outlet_id:
        query = query.filter(Stock.outlet_id == outlet_id)
    status = request.args.get("status", "")
    if status == "low":
        query = query.filter(Stock.quantity <= Stock.min_quantity, Stock.quantity > 0)
    elif status == "out":
        query = query.filter(Stock.quantity <= 0)
    search = (request.args.get("search") or "").strip()
    if search:
        query = query.filter(or_(Product.name.ilike(f"%{search}%"), Product.sku.ilike(f"%{search}%")))
    per_page = min(max(request.args.get("per_page", type=int) or 50, 1), 100)
    page = request.args.get("page", type=int) or 1
    total = query.count()
    rows = query.order_by(Stock.quantity).offset((page - 1) * per_page).limit(per_page).all()
    return jsonify(paginate_response([stock_resource(row) for row in rows], total, page, per_page))


@api_v1.get("/stocks/<int:stock_id>")
@token_required
@abilities_required("read")
def stocks_show(stock_id):
    stock = db.session.get(Stock, stock_id)
    if stock is None:
        return jsonify({"message": "Not Found"}), 404
    return jsonify({"data": stock_resource(stock)})


@api_v1.post("/stocks/movements")
@token_required
@abilities_required("write")
def stocks_store():
    data = _body()
    errors = {}
    outlet_id = data.get("outlet_id")
    if outlet_id not in (None, ""):
        if not db.session.get(Outlet, int(outlet_id)):
            errors["outlet_id"] = ["The selected outlet id is invalid."]
    product = db.session.get(Product, int(data["product_id"])) if str(data.get("product_id", "")).isdigit() else None
    if product is None or product.deleted_at is not None:
        errors["product_id"] = ["The selected product id is invalid."]
    if data.get("type") not in ("in", "out", "adjustment"):
        errors["type"] = ["The selected type is invalid."]
    try:
        quantity = float(data.get("quantity"))
        if quantity < 0 or quantity > 1000000:
            errors["quantity"] = ["The quantity must be between 0 and 1000000."]
    except (TypeError, ValueError):
        errors["quantity"] = ["The quantity field is required."]
    if data.get("note") is not None and len(str(data["note"])) > 255:
        errors["note"] = ["The note field must not be greater than 255 characters."]
    if errors:
        return validation_error(errors)

    outlet = _outlet_or_default(outlet_id)
    if outlet is None:
        return validation_error({"outlet_id": ["Belum ada outlet. Jalankan seeder terlebih dahulu."]})
    occurred_at = _parse_datetime(data.get("occurred_at"))
    ledger = StockLedger()
    if data["type"] == "adjustment":
        current = db.session.query(func.coalesce(func.sum(StockMovement.quantity), 0)).filter(
            StockMovement.outlet_id == outlet.id, StockMovement.product_id == product.id
        ).scalar() or 0
        delta = float(data["quantity"]) - float(current)
        if abs(delta) < 0.005:
            return validation_error({"quantity": ["Jumlah tersebut sama dengan saldo saat ini."]})
        movement = ledger.record(outlet, product, "adjustment", delta, "stock-opname", data.get("note"), occurred_at)
    else:
        if float(data["quantity"]) <= 0:
            return validation_error({"quantity": ["Jumlah harus lebih dari nol."]})
        movement = ledger.record(outlet, product, data["type"], float(data["quantity"]), None, data.get("note"), occurred_at)
    db.session.commit()
    stock = db.session.query(Stock).filter(
        Stock.outlet_id == outlet.id, Stock.product_id == product.id
    ).first()
    return jsonify({"movement": movement_resource(movement), "stock": stock_resource(stock)}), 201


@api_v1.patch("/stocks/<int:stock_id>")
@token_required
@abilities_required("write")
@admin_required
def stocks_update(stock_id):
    stock = db.session.get(Stock, stock_id)
    if stock is None:
        return jsonify({"message": "Not Found"}), 404
    data = _body()
    try:
        minimum = float(data.get("min_quantity"))
        if minimum < 0 or minimum > 1000000:
            raise ValueError
    except (TypeError, ValueError):
        return validation_error({"min_quantity": ["The min quantity must be between 0 and 1000000."]})
    StockLedger().set_minimum(stock.outlet, stock.product, minimum)
    db.session.commit()
    return jsonify({"data": stock_resource(stock)})


@api_v1.post("/stocks/rebuild")
@token_required
@abilities_required("write")
@admin_required
def stocks_rebuild():
    balances = (
        db.session.query(
            StockMovement.outlet_id,
            StockMovement.product_id,
            func.sum(StockMovement.quantity).label("balance"),
        )
        .group_by(StockMovement.outlet_id, StockMovement.product_id)
        .all()
    )
    for outlet_id, product_id, balance in balances:
        db.session.query(Stock).filter(
            Stock.outlet_id == outlet_id, Stock.product_id == product_id
        ).update({"quantity": balance, "updated_at": datetime.utcnow()})
    db.session.commit()
    return jsonify({"message": "Saldo stok dihitung ulang.", "series": len(balances)})


@api_v1.get("/transactions")
@token_required
@abilities_required("read")
def transactions_index():
    for field in ("from", "to"):
        value = request.args.get(field)
        if value and not re.match(r"^\d{4}-\d{2}-\d{2}$", value):
            return validation_error({field: [f"The {field} does not match the format Y-m-d."]})
    query = db.session.query(Transaction).options(
        joinedload(Transaction.outlet), selectinload(Transaction.items).joinedload(TransactionItem.product)
    )
    search = (request.args.get("search") or "").strip()
    if search:
        query = query.filter(Transaction.receipt_number.ilike(f"%{search}%"))
    outlet_id = request.args.get("outlet_id", type=int)
    if outlet_id:
        query = query.filter(Transaction.outlet_id == outlet_id)
    payment = (request.args.get("payment") or "").strip()
    if payment:
        query = query.filter(Transaction.payment_method == payment)
    if request.args.get("from"):
        query = query.filter(Transaction.business_date >= request.args["from"])
    if request.args.get("to"):
        query = query.filter(Transaction.business_date <= request.args["to"])
    per_page = min(max(request.args.get("per_page", type=int) or 25, 1), 100)
    page = request.args.get("page", type=int) or 1
    total = query.count()
    rows = query.order_by(Transaction.occurred_at.desc()).offset((page - 1) * per_page).limit(per_page).all()
    return jsonify(paginate_response([transaction_resource(row) for row in rows], total, page, per_page))


@api_v1.get("/transactions/<int:transaction_id>")
@token_required
@abilities_required("read")
def transactions_show(transaction_id):
    transaction = db.session.get(Transaction, transaction_id)
    if transaction is None:
        return jsonify({"message": "Not Found"}), 404
    return jsonify({"data": transaction_resource(transaction)})


@api_v1.post("/transactions")
@token_required
@abilities_required("write")
@admin_required
def transactions_store():
    data = _body()
    errors = {}
    outlet = db.session.get(Outlet, int(data["outlet_id"])) if str(data.get("outlet_id", "")).isdigit() else None
    if outlet is None:
        errors["outlet_id"] = ["The selected outlet id is invalid."]
    if not data.get("payment_method"):
        errors["payment_method"] = ["The payment method field is required."]
    items = data.get("items")
    if not isinstance(items, list) or not (1 <= len(items) <= 20):
        errors["items"] = ["The items field is required."]
    else:
        seen = set()
        for index, item in enumerate(items):
            product_id = item.get("product_id") if isinstance(item, dict) else None
            if not str(product_id or "").isdigit() or db.session.get(Product, int(product_id)) is None:
                errors[f"items.{index}.product_id"] = ["The selected items.product_id is invalid."]
            elif int(product_id) in seen:
                errors[f"items.{index}.product_id"] = ["The items.product_id field has a duplicate value."]
            else:
                seen.add(int(product_id))
            quantity = item.get("quantity") if isinstance(item, dict) else None
            try:
                quantity = int(quantity)
                if quantity < 1 or quantity > 999:
                    raise ValueError
            except (TypeError, ValueError):
                errors[f"items.{index}.quantity"] = ["The items.quantity must be between 1 and 999."]
    if errors:
        return validation_error(errors)
    occurred_at = _parse_datetime(data.get("occurred_at"))
    transaction = SalesRecorder().record(
        outlet=outlet,
        lines=items,
        occurred_at=occurred_at,
        payment_method=data["payment_method"],
        uses_loyalty_card=bool(data.get("uses_loyalty_card", False)),
        note=data.get("note"),
    )
    db.session.commit()
    return jsonify({"data": transaction_resource(transaction)}), 201


@api_v1.delete("/transactions/<int:transaction_id>")
@token_required
@abilities_required("write")
@admin_required
def transactions_destroy(transaction_id):
    transaction = db.session.get(Transaction, transaction_id)
    if transaction is None:
        return jsonify({"message": "Not Found"}), 404
    if transaction.source != "manual":
        return validation_error({"transaction": ["Transaksi hasil impor tidak dapat dihapus."]})
    SalesRecorder.void(transaction)
    db.session.commit()
    return jsonify({"message": "Transaksi dibatalkan dan stok dikembalikan."})


@api_v1.get("/dashboard/summary")
@token_required
@abilities_required("read")
def dashboard_summary():
    days = request.args.get("days", type=int) or 30
    if days not in DashboardStats.PERIODS:
        days = 30
    outlet_id = request.args.get("outlet_id", type=int) or _default_outlet_id()
    stats = DashboardStats().build(days, outlet_id)
    outlets = db.session.query(Outlet).order_by(Outlet.code).all()
    return jsonify(
        {
            "stats": stats,
            "filters": {"days": days, "outlet_id": outlet_id},
            "outlets": [outlet_resource(outlet) for outlet in outlets],
        }
    )


def _forward_ml(endpoint, payload):
    ml = MlClient()
    try:
        response = ml.post(endpoint, payload)
    except MlUnavailable as exc:
        return jsonify({"message": str(exc)}), 503
    if response.status_code >= 400:
        try:
            body = response.json()
        except ValueError:
            body = {}
        detail = (body.get("error") or {}).get("message") if isinstance(body.get("error"), dict) else None
        return jsonify(
            {
                "message": detail or "Layanan prediksi menolak permintaan.",
                "details": (body.get("error") or {}).get("details") if isinstance(body.get("error"), dict) else None,
            }
        ), 422 if response.status_code == 422 else 503
    return jsonify({"data": response.json()})


@api_v1.get("/predictions/sales-forecast")
@token_required
@abilities_required("read")
def predictions_sales():
    data = request.args
    outlet = db.session.get(Outlet, data.get("outlet_id", type=int)) if data.get("outlet_id", type=int) else None
    if outlet is None:
        return validation_error({"outlet_id": ["The selected outlet id is invalid."]})
    horizon = int(data.get("horizon_days") or 7)
    if horizon < 1 or horizon > 14:
        return validation_error({"horizon_days": ["The horizon days must be between 1 and 14."]})
    return _forward_ml("/sales-forecast", {"outlet": outlet.code, "horizon_days": horizon})


@api_v1.get("/predictions/demand-forecast")
@token_required
@abilities_required("read")
def predictions_demand():
    data = request.args
    outlet = db.session.get(Outlet, data.get("outlet_id", type=int)) if data.get("outlet_id", type=int) else None
    product = db.session.get(Product, data.get("product_id", type=int)) if data.get("product_id", type=int) else None
    if outlet is None or product is None:
        return validation_error({"outlet_id": ["The selected outlet id is invalid."]})
    horizon = int(data.get("horizon_days") or 7)
    return _forward_ml("/demand-forecast", {"outlet": outlet.code, "product": product.name, "horizon_days": horizon})


@api_v1.get("/predictions/stock")
@token_required
@abilities_required("read")
def predictions_stock():
    data = request.args
    outlet = db.session.get(Outlet, data.get("outlet_id", type=int)) if data.get("outlet_id", type=int) else None
    product = db.session.get(Product, data.get("product_id", type=int)) if data.get("product_id", type=int) else None
    if outlet is None or product is None:
        return validation_error({"outlet_id": ["The selected outlet id is invalid."]})
    available = db.session.query(Stock.quantity).filter(
        Stock.outlet_id == outlet.id, Stock.product_id == product.id
    ).scalar() or 0
    return _forward_ml(
        "/stock-prediction",
        {
            "outlet": outlet.code,
            "product": product.sku,
            "horizon_days": int(data.get("horizon_days") or 7),
            "available_stock": float(available),
        },
    )
