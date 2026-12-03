import re
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP

from flask import Blueprint, current_app, jsonify, request, session
from flask_login import current_user, login_user, logout_user
from flask_wtf.csrf import generate_csrf
from passlib.hash import bcrypt as passlib_bcrypt
from sqlalchemy import func, or_
from sqlalchemy.orm import joinedload, selectinload

from .auth import web_admin_required
from .extensions import db
from .models import (
    Outlet,
    Product,
    Stock,
    StockMovement,
    Transaction,
    TransactionItem,
    User,
)
from .serializers import outlet_resource, transaction_resource, user_resource
from .services.dashboard_stats import DashboardStats
from .services.ml_client import MlClient, MlUnavailable
from .services.sales_recorder import SalesRecorder
from .services.stock_ledger import StockLedger
from .utils import f, iso, paginator_props, validation_error

web_api = Blueprint("web_api", __name__, url_prefix="/web-api")


def _body() -> dict:
    return request.get_json(silent=True) or {}


def _round(value, places=2):
    quant = Decimal(1).scaleb(-places)
    return float(Decimal(str(value)).quantize(quant, rounding=ROUND_HALF_UP))


def _auth_payload():
    flash = session.get("flash") or {}
    return {
        "authUser": user_resource(current_user) if current_user.is_authenticated else None,
        "flash": {"success": flash.get("success")},
        "csrf_token": generate_csrf(),
    }


@web_api.get("/session")
def session_info():
    return jsonify(_auth_payload())


@web_api.post("/login")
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

    user = db.session.query(User).filter(User.email == email).first()
    if user is None or not user.verify_password(password):
        return validation_error({"email": ["Email atau password salah."]})
    if not user.is_admin():
        return validation_error(
            {"email": ["Akun ini hanya untuk aplikasi mobile. Masuk sebagai admin untuk membuka dashboard."]}
        )
    login_user(user, remember=bool(data.get("remember", False)))
    session.permanent = True
    return jsonify({"user": user_resource(user), "redirect": "/dashboard"})


@web_api.post("/logout")
def logout():
    logout_user()
    session.clear()
    return jsonify({"redirect": "/login"})


@web_api.get("/dashboard")
@web_admin_required
def dashboard():
    days = request.args.get("days", type=int) or 30
    if days not in DashboardStats.PERIODS:
        days = 30
    outlet_id = request.args.get("outlet", type=int) or None
    stats = DashboardStats().build(days, outlet_id)

    try:
        outlet = db.session.get(Outlet, outlet_id) if outlet_id else None
        response = MlClient().post(
            "/sales-forecast",
            {"outlet": outlet.code if outlet else None, "horizon_days": 7},
        )
        sales_forecast = response.json() if response.status_code < 400 else {"error": "Prediksi penjualan tidak tersedia."}
    except MlUnavailable:
        sales_forecast = {"error": "Layanan prediksi sedang tidak tersedia."}
    except Exception:
        sales_forecast = {"error": "Prediksi penjualan tidak tersedia."}

    recent_query = (
        db.session.query(Transaction)
        .options(joinedload(Transaction.outlet), selectinload(Transaction.items).joinedload(TransactionItem.product))
        .order_by(Transaction.occurred_at.desc())
        .limit(6)
    )
    recent = [
        {
            "id": row.id,
            "receipt_number": row.receipt_number,
            "outlet": row.outlet.code if row.outlet else None,
            "occurred_at": iso(row.occurred_at),
            "total_amount": f(row.total_amount),
            "items": [
                {"name": item.product.name if item.product else "Unknown", "quantity": item.quantity}
                for item in row.items
            ],
        }
        for row in recent_query
    ]
    outlets = db.session.query(Outlet).order_by(Outlet.code).all()
    return jsonify(
        {
            "stats": stats,
            "filters": {"days": days, "outlet": outlet_id},
            "outlets": [outlet_resource(outlet) for outlet in outlets],
            "recent": recent,
            "sales_forecast": sales_forecast,
        }
    )


@web_api.get("/products")
@web_admin_required
def products():
    search = (request.args.get("search") or "").strip()
    sold = func.coalesce(func.sum(TransactionItem.quantity), 0).label("sold_quantity")
    query = (
        db.session.query(Product, sold)
        .outerjoin(TransactionItem, TransactionItem.product_id == Product.id)
        .filter(Product.deleted_at.is_(None))
    )
    if search:
        query = query.filter(Product.name.ilike(f"%{search}%"))
    rows = query.group_by(Product.id).order_by(Product.name).all()
    return jsonify(
        {
            "products": [
                {
                    "id": product.id,
                    "sku": product.sku,
                    "name": product.name,
                    "category": product.category,
                    "unit": product.unit,
                    "sell_price": f(product.sell_price),
                    "is_active": bool(product.is_active),
                    "sold_quantity": int(sold_quantity or 0),
                }
                for product, sold_quantity in rows
            ],
            "filters": {"search": search},
        }
    )


def _validate_web_product(product=None):
    data = _body()
    errors = {}
    name = data.get("name")
    if not isinstance(name, str) or not name.strip():
        errors["name"] = ["The name field is required."]
    elif len(name) > 255:
        errors["name"] = ["The name field must not be greater than 255 characters."]
    else:
        exists = db.session.query(Product.id).filter(Product.name == name).first()
        if exists and (product is None or exists[0] != product.id):
            errors["name"] = ["The name has already been taken."]
    sku = data.get("sku")
    if sku not in (None, ""):
        if len(str(sku)) > 32:
            errors["sku"] = ["The sku field must not be greater than 32 characters."]
        else:
            exists = db.session.query(Product.id).filter(Product.sku == sku).first()
            if exists and (product is None or exists[0] != product.id):
                errors["sku"] = ["The sku has already been taken."]
    if data.get("category") not in (None, "") and len(str(data["category"])) > 48:
        errors["category"] = ["The category field must not be greater than 48 characters."]
    if not isinstance(data.get("unit"), str) or not data.get("unit"):
        errors["unit"] = ["The unit field is required."]
    elif len(data["unit"]) > 16:
        errors["unit"] = ["The unit field must not be greater than 16 characters."]
    try:
        price = float(data.get("sell_price"))
        if price < 0 or price > 10000000:
            errors["sell_price"] = ["The sell price must be between 0 and 10000000."]
    except (TypeError, ValueError):
        errors["sell_price"] = ["The sell price field is required."]
    if errors:
        return None, errors
    return data, None


@web_api.post("/products")
@web_admin_required
def products_store():
    data, errors = _validate_web_product()
    if errors:
        return validation_error(errors)
    now = datetime.utcnow()
    product = Product(
        name=data["name"],
        sku=data.get("sku") or None,
        category=data.get("category") or None,
        unit=data["unit"],
        sell_price=data["sell_price"],
        buy_price=0,
        is_active=bool(data.get("is_active", True)),
        created_at=now,
        updated_at=now,
    )
    db.session.add(product)
    db.session.commit()
    return jsonify({"message": "Produk ditambahkan."})


@web_api.patch("/products/<int:product_id>")
@web_admin_required
def products_update(product_id):
    product = db.session.get(Product, product_id)
    if product is None or product.deleted_at is not None:
        return jsonify({"message": "Not Found"}), 404
    data, errors = _validate_web_product(product)
    if errors:
        return validation_error(errors)
    product.name = data["name"]
    product.sku = data.get("sku") or None
    product.category = data.get("category") or None
    product.unit = data["unit"]
    product.sell_price = data["sell_price"]
    product.is_active = bool(data.get("is_active", True))
    product.updated_at = datetime.utcnow()
    db.session.commit()
    return jsonify({"message": "Produk diperbarui."})


def _stock_overview(stocks):
    status = {}
    summary = {"series": 0, "safe": 0, "low": 0, "out": 0, "units": 0.0}
    for stock in stocks:
        quantity = float(stock.quantity)
        bucket = "out" if quantity <= 0 else ("low" if quantity <= float(stock.min_quantity) else "safe")
        code = stock.outlet.code if stock.outlet else ""
        status.setdefault(code, {"outlet": code, "safe": 0, "low": 0, "out": 0})
        status[code][bucket] += 1
        summary["series"] += 1
        summary[bucket] += 1
        summary["units"] += quantity
    summary["units"] = round(summary["units"], 2)
    return {
        "status": [status[key] for key in sorted(status)],
        "summary": summary,
    }


@web_api.get("/stock")
@web_admin_required
def stock_index():
    outlet_id = request.args.get("outlet", type=int) or None
    status_filter = request.args.get("status", "")
    query = db.session.query(Stock).options(joinedload(Stock.outlet), joinedload(Stock.product))
    if outlet_id:
        query = query.filter(Stock.outlet_id == outlet_id)
    if status_filter == "low":
        query = query.filter(Stock.quantity <= Stock.min_quantity, Stock.quantity > 0)
    elif status_filter == "out":
        query = query.filter(Stock.quantity <= 0)

    page = request.args.get("page", type=int) or 1
    per_page = 25
    total = query.count()
    rows = query.order_by(Stock.updated_at.desc(), Stock.id.desc()).offset((page - 1) * per_page).limit(per_page).all()
    data = [
        {
            "id": row.id,
            "outlet_id": row.outlet_id,
            "product_id": row.product_id,
            "outlet": row.outlet.code if row.outlet else None,
            "product": row.product.name if row.product else None,
            "sku": row.product.sku if row.product else None,
            "unit": row.product.unit if row.product else None,
            "quantity": f(row.quantity),
            "min_quantity": f(row.min_quantity),
            "updated_at": iso(row.updated_at),
        }
        for row in rows
    ]

    overview_query = db.session.query(Stock).options(joinedload(Stock.outlet))
    if outlet_id:
        overview_query = overview_query.filter(Stock.outlet_id == outlet_id)
    overview = _stock_overview(overview_query.all())

    movements = (
        db.session.query(StockMovement)
        .options(joinedload(StockMovement.outlet), joinedload(StockMovement.product))
        .order_by(StockMovement.occurred_at.desc())
        .limit(12)
        .all()
    )
    return jsonify(
        {
            "stocks": paginator_props(total, page, per_page, data),
            "movements": [
                {
                    "id": movement.id,
                    "outlet": movement.outlet.code if movement.outlet else None,
                    "product": movement.product.name if movement.product else None,
                    "unit": movement.product.unit if movement.product else None,
                    "type": movement.type,
                    "quantity": f(movement.quantity),
                    "note": movement.note,
                    "occurred_at": iso(movement.occurred_at),
                }
                for movement in movements
            ],
            "filters": {"outlet": outlet_id, "status": status_filter},
            "outlets": [{"id": outlet.id, "code": outlet.code} for outlet in db.session.query(Outlet).order_by(Outlet.code)],
            "as_of": DashboardStats().stock_as_of(outlet_id),
            "products": [
                {"id": product.id, "name": product.name, "sku": product.sku, "unit": product.unit}
                for product in db.session.query(Product)
                .filter(Product.is_active.is_(True), Product.deleted_at.is_(None))
                .order_by(Product.name)
            ],
            "summary": overview["summary"],
            "chart": {"status": overview["status"]},
        }
    )


@web_api.post("/stock")
@web_admin_required
def stock_store():
    data = _body()
    errors = {}
    outlet = db.session.get(Outlet, int(data["outlet_id"])) if str(data.get("outlet_id", "")).isdigit() else None
    product = db.session.get(Product, int(data["product_id"])) if str(data.get("product_id", "")).isdigit() else None
    if outlet is None:
        errors["outlet_id"] = ["The selected outlet id is invalid."]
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
    occurred_at = None
    if data.get("occurred_at"):
        try:
            occurred_at = datetime.fromisoformat(str(data["occurred_at"]).replace("Z", "+00:00")).replace(tzinfo=None)
        except ValueError:
            errors["occurred_at"] = ["The occurred at is not a valid date."]
    if errors:
        return validation_error(errors)

    ledger = StockLedger()
    if data["type"] == "adjustment":
        current = db.session.query(func.coalesce(func.sum(StockMovement.quantity), 0)).filter(
            StockMovement.outlet_id == outlet.id, StockMovement.product_id == product.id
        ).scalar() or 0
        delta = float(data["quantity"]) - float(current)
        if abs(delta) < 0.005:
            return validation_error({"quantity": ["Jumlah tersebut sama dengan saldo saat ini."]})
        ledger.record(outlet, product, "adjustment", delta, "stock-opname", data.get("note"), occurred_at)
    else:
        if float(data["quantity"]) <= 0:
            return validation_error({"quantity": ["Jumlah harus lebih dari nol."]})
        ledger.record(outlet, product, data["type"], float(data["quantity"]), None, data.get("note"), occurred_at)
    db.session.commit()
    return jsonify({"message": "Pergerakan stok tercatat."})


@web_api.patch("/stock/<int:stock_id>")
@web_admin_required
def stock_update(stock_id):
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
    return jsonify({"message": "Batas minimum stok diperbarui."})


@web_api.post("/stock/rebuild")
@web_admin_required
def stock_rebuild():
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
    return jsonify({"message": "Saldo stok dihitung ulang."})


@web_api.get("/transactions")
@web_admin_required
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
    outlet_id = request.args.get("outlet", type=int)
    if outlet_id:
        query = query.filter(Transaction.outlet_id == outlet_id)
    payment = (request.args.get("payment") or "").strip()
    if payment:
        query = query.filter(Transaction.payment_method == payment)
    if request.args.get("from"):
        query = query.filter(Transaction.business_date >= request.args["from"])
    if request.args.get("to"):
        query = query.filter(Transaction.business_date <= request.args["to"])

    page = request.args.get("page", type=int) or 1
    per_page = 25
    total = query.count()
    rows = query.order_by(Transaction.occurred_at.desc()).offset((page - 1) * per_page).limit(per_page).all()
    data = [
        {
            "id": row.id,
            "receipt_number": row.receipt_number,
            "occurred_at": iso(row.occurred_at),
            "outlet": row.outlet.code if row.outlet else None,
            "payment_method": row.payment_method,
            "uses_loyalty_card": bool(row.uses_loyalty_card),
            "total_items": row.total_items,
            "net_sales": f(row.net_sales),
            "tax": f(row.tax),
            "total_amount": f(row.total_amount),
            "source": row.source,
            "items": [
                {"name": item.product.name if item.product else "Unknown", "quantity": item.quantity}
                for item in row.items
            ],
        }
        for row in rows
    ]
    return jsonify(
        {
            "transactions": paginator_props(total, page, per_page, data),
            "filters": {
                "search": search,
                "outlet": outlet_id,
                "payment": payment,
                "from": request.args.get("from", ""),
                "to": request.args.get("to", ""),
            },
            "outlets": [{"id": outlet.id, "code": outlet.code} for outlet in db.session.query(Outlet).order_by(Outlet.code)],
            "payments": [
                row[0]
                for row in db.session.query(Transaction.payment_method)
                .distinct()
                .order_by(Transaction.payment_method)
                .all()
            ],
            "products": [
                {
                    "id": product.id,
                    "name": product.name,
                    "sku": product.sku,
                    "unit": product.unit,
                    "sell_price": f(product.sell_price),
                }
                for product in db.session.query(Product)
                .filter(Product.is_active.is_(True), Product.deleted_at.is_(None))
                .order_by(Product.name)
            ],
        }
    )


@web_api.post("/transactions")
@web_admin_required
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
            try:
                quantity = int(item.get("quantity"))
                if quantity < 1 or quantity > 999:
                    raise ValueError
            except (TypeError, ValueError):
                errors[f"items.{index}.quantity"] = ["The items.quantity must be between 1 and 999."]
    occurred_at = None
    if data.get("occurred_at"):
        try:
            occurred_at = datetime.fromisoformat(str(data["occurred_at"]).replace("Z", "+00:00")).replace(tzinfo=None)
        except ValueError:
            errors["occurred_at"] = ["The occurred at is not a valid date."]
    if errors:
        return validation_error(errors)
    transaction = SalesRecorder().record(
        outlet=outlet,
        lines=items,
        occurred_at=occurred_at,
        payment_method=data["payment_method"],
        uses_loyalty_card=bool(data.get("uses_loyalty_card", False)),
        note=data.get("note"),
    )
    db.session.commit()
    return jsonify({"message": f"Transaksi {transaction.id} tercatat.", "redirect": "/transactions"})


@web_api.get("/users")
@web_admin_required
def users_index():
    users = db.session.query(User).order_by(User.name).all()
    return jsonify(
        {
            "users": [
                {
                    "id": user.id,
                    "name": user.name,
                    "email": user.email,
                    "role": user.role,
                    "created_at": iso(user.created_at),
                }
                for user in users
            ]
        }
    )


@web_api.post("/users")
@web_admin_required
def users_store():
    data = _body()
    errors = {}
    name = str(data.get("name") or "").strip()
    email = str(data.get("email") or "").strip()
    password = str(data.get("password") or "")
    if not name:
        errors["name"] = ["The name field is required."]
    elif len(name) > 255:
        errors["name"] = ["The name field must not be greater than 255 characters."]
    if not email or not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
        errors["email"] = ["The email field must be a valid email address."]
    elif len(email) > 255:
        errors["email"] = ["The email field must not be greater than 255 characters."]
    elif db.session.query(User.id).filter(User.email == email).first():
        errors["email"] = ["The email has already been taken."]
    if len(password) < 8:
        errors["password"] = ["The password field must be at least 8 characters."]
    if errors:
        return validation_error(errors)
    now = datetime.utcnow()
    hashed = passlib_bcrypt.using(rounds=current_app.config["BCRYPT_ROUNDS"]).hash(password)
    db.session.add(
        User(
            name=name,
            email=email,
            password=hashed,
            role=User.ROLE_USER,
            created_at=now,
            updated_at=now,
        )
    )
    db.session.commit()
    return jsonify({"message": "Akun mobile dibuat."})


@web_api.patch("/users/<int:user_id>/password")
@web_admin_required
def users_password(user_id):
    user = db.session.get(User, user_id)
    if user is None:
        return jsonify({"message": "Not Found"}), 404
    data = _body()
    password = str(data.get("password") or "")
    if len(password) < 8:
        return validation_error({"password": ["The password field must be at least 8 characters."]})
    user.password = passlib_bcrypt.using(rounds=current_app.config["BCRYPT_ROUNDS"]).hash(password)
    user.updated_at = datetime.utcnow()
    db.session.commit()
    return jsonify({"message": "Kata sandi diperbarui."})
