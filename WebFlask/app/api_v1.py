import json
import re
import secrets
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP

from flask import Blueprint, current_app, g, jsonify, request, session
from flask_login import current_user, login_user, logout_user
from flask_wtf.csrf import generate_csrf
from passlib.hash import bcrypt as passlib_bcrypt
from sqlalchemy import and_, func, or_
from sqlalchemy.orm import joinedload, selectinload

from .auth import abilities_required, admin_required, auth_required, bearer_token, hash_token
from .extensions import csrf, db
from .models import (
    Notification,
    NotificationRead,
    Outlet,
    PersonalAccessToken,
    Product,
    PushDevice,
    Stock,
    StockMovement,
    Transaction,
    TransactionItem,
    User,
)
from .serializers import (
    movement_resource,
    notification_resource,
    outlet_resource,
    push_device_resource,
    product_resource,
    stock_resource,
    transaction_resource,
    user_resource,
)
from .services.dashboard_stats import DashboardStats
from .services.ml_client import MlClient, MlUnavailable
from .services.notifications import NotificationService
from .services.sales_recorder import SalesRecorder
from .services.stock_ledger import StockLedger
from .utils import f, iso, paginate_response, utcnow, validation_error

api_v1 = Blueprint("api_v1", __name__, url_prefix="/api/v1")


def _body() -> dict:
    return request.get_json(silent=True) or {}


def _round(value, places=2):
    quant = Decimal(1).scaleb(-places)
    return float(Decimal(str(value)).quantize(quant, rounding=ROUND_HALF_UP))


@api_v1.before_request
def _csrf_for_session():
    if request.method not in {"POST", "PUT", "PATCH", "DELETE"}:
        return None
    if request.endpoint == "api_v1.login":
        if _body().get("client") == "web":
            csrf.protect()
        return None
    if bearer_token():
        return None
    if current_user.is_authenticated:
        csrf.protect()
    return None


def _outlet_scope():
    raw = request.args.get("outlet_id")
    if raw is None:
        return None, None
    raw = str(raw).strip()
    if raw == "" or raw.lower() == "all":
        return None, None
    if not raw.isdigit():
        return None, (jsonify({"message": "The selected outlet id is invalid."}), 422)
    return int(raw) or None, None


def _outlet_or_default(outlet_id):
    if outlet_id not in (None, "") and str(outlet_id).isdigit() and int(outlet_id) > 0:
        return db.session.get(Outlet, int(outlet_id))
    return db.session.query(Outlet).order_by(Outlet.id).first()


def _auth_payload():
    flash = session.get("flash") or {}
    return {
        "authUser": user_resource(current_user) if current_user.is_authenticated else None,
        "flash": {"success": flash.get("success")},
        "csrf_token": generate_csrf(),
    }


def _stock_totals(product_ids):
    if not product_ids:
        return {}
    rows = (
        db.session.query(
            Stock.product_id,
            func.coalesce(func.sum(Stock.quantity), 0),
            func.coalesce(func.sum(Stock.min_quantity), 0),
        )
        .filter(Stock.product_id.in_(product_ids))
        .group_by(Stock.product_id)
        .all()
    )
    return {product_id: (float(quantity), float(minimum)) for product_id, quantity, minimum in rows}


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
    return {"status": [status[key] for key in sorted(status)], "summary": summary}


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


def _parse_datetime_arg(field):
    try:
        return _parse_datetime(request.args.get(field)), None
    except ValueError:
        return None, validation_error({field: [f"The {field} must be a valid date."]})


@api_v1.get("/health")
def health():
    db.session.execute(db.text("select 1"))
    return jsonify(
        {
            "status": "ok",
            "database": db.session.get_bind().url.database,
            "time": utcnow().replace(microsecond=0).isoformat() + "+00:00",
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

    client = data.get("client")
    if client == "web":
        if not user.is_admin():
            return validation_error(
                {"email": ["Akun ini hanya untuk aplikasi mobile. Masuk sebagai admin untuk membuka dashboard."]}
            )
        login_user(user, remember=bool(data.get("remember", False)))
        session.permanent = True
        return jsonify(
            {
                "user": user_resource(user),
                "redirect": "/dashboard",
                "csrf_token": generate_csrf(),
            }
        )
    if client == "mobile" and user.is_admin():
        return jsonify({"message": "Akun admin hanya dapat masuk melalui dashboard web."}), 403

    plain = secrets.token_hex(20)
    now = utcnow()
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


@api_v1.get("/auth/session")
def session_info():
    return jsonify(_auth_payload())


@api_v1.get("/auth/me")
@auth_required
def me():
    return jsonify({"data": user_resource(g.current_user)})


@api_v1.post("/auth/logout")
@auth_required
def logout():
    if getattr(g, "auth_via", None) == "token":
        db.session.delete(g.current_token)
        db.session.commit()
        return jsonify({"message": "Logout berhasil."})
    logout_user()
    session.clear()
    return jsonify(
        {"message": "Logout berhasil.", "redirect": "/login", "csrf_token": generate_csrf()}
    )


@api_v1.get("/outlets")
@auth_required
@abilities_required("read")
def outlets_index():
    outlets = db.session.query(Outlet).order_by(Outlet.code).all()
    return jsonify({"data": [outlet_resource(outlet) for outlet in outlets]})


@api_v1.get("/outlets/<int:outlet_id>")
@auth_required
@abilities_required("read")
def outlets_show(outlet_id):
    outlet = db.session.get(Outlet, outlet_id)
    if outlet is None:
        return jsonify({"message": "Not Found"}), 404
    return jsonify({"data": outlet_resource(outlet)})


@api_v1.get("/products")
@auth_required
@abilities_required("read")
def products_index():
    outlet_id, error = _outlet_scope()
    if error:
        return error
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
    totals = _stock_totals([product.id for product, _ in rows]) if outlet_id is None else None
    data = [
        product_resource(
            product,
            _product_stock(product.id, outlet_id) if outlet_id else None,
            sold_quantity,
            totals=totals.get(product.id, (0.0, 0.0)) if totals is not None else None,
        )
        for product, sold_quantity in rows
    ]
    return jsonify(paginate_response(data, total, page, per_page))


@api_v1.get("/products/<int:product_id>")
@auth_required
@abilities_required("read")
def products_show(product_id):
    product = db.session.get(Product, product_id)
    if product is None or product.deleted_at is not None:
        return jsonify({"message": "Not Found"}), 404
    outlet_id, error = _outlet_scope()
    if error:
        return error
    sold = db.session.query(func.coalesce(func.sum(TransactionItem.quantity), 0)).filter(
        TransactionItem.product_id == product.id
    ).scalar()
    totals = _stock_totals([product.id]).get(product.id, (0.0, 0.0)) if outlet_id is None else None
    return jsonify(
        {
            "data": product_resource(
                product,
                _product_stock(product.id, outlet_id) if outlet_id else None,
                sold,
                totals=totals,
            )
        }
    )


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
        if not str(outlet_id).isdigit() or not db.session.get(Outlet, int(outlet_id)):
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
@auth_required
@abilities_required("write")
@admin_required
def products_store():
    data, errors = _product_payload()
    if errors:
        return validation_error(errors)
    outlet = _outlet_or_default(data.get("outlet_id"))
    if outlet is None:
        return validation_error({"outlet_id": ["Belum ada outlet. Jalankan seeder terlebih dahulu."]})
    now = utcnow()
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
@auth_required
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
    product.updated_at = utcnow()
    _apply_stock(outlet, product, data, StockLedger())
    db.session.commit()
    sold = db.session.query(func.coalesce(func.sum(TransactionItem.quantity), 0)).filter(
        TransactionItem.product_id == product.id
    ).scalar()
    return jsonify({"data": product_resource(product, _product_stock(product.id, outlet.id), sold)})


@api_v1.patch("/products/<int:product_id>/supplier")
@auth_required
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
    product.updated_at = utcnow()
    db.session.commit()
    outlet_id, error = _outlet_scope()
    if error:
        return error
    sold = db.session.query(func.coalesce(func.sum(TransactionItem.quantity), 0)).filter(
        TransactionItem.product_id == product.id
    ).scalar()
    totals = _stock_totals([product.id]).get(product.id, (0.0, 0.0)) if outlet_id is None else None
    return jsonify(
        {
            "data": product_resource(
                product,
                _product_stock(product.id, outlet_id) if outlet_id else None,
                sold,
                totals=totals,
            )
        }
    )


@api_v1.delete("/products/<int:product_id>")
@auth_required
@abilities_required("write")
@admin_required
def products_destroy(product_id):
    product = db.session.get(Product, product_id)
    if product is None or product.deleted_at is not None:
        return jsonify({"message": "Not Found"}), 404
    product.deleted_at = utcnow()
    product.updated_at = utcnow()
    db.session.commit()
    return jsonify({"message": "Produk dihapus."})


@api_v1.get("/stocks")
@auth_required
@abilities_required("read")
def stocks_index():
    query = (
        db.session.query(Stock)
        .join(Product, Product.id == Stock.product_id)
        .filter(Product.deleted_at.is_(None))
        .options(joinedload(Stock.outlet), joinedload(Stock.product))
    )
    outlet_id, error = _outlet_scope()
    if error:
        return error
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
@auth_required
@abilities_required("read")
def stocks_show(stock_id):
    stock = db.session.get(Stock, stock_id)
    if stock is None:
        return jsonify({"message": "Not Found"}), 404
    return jsonify({"data": stock_resource(stock)})


@api_v1.get("/stocks/summary")
@auth_required
@abilities_required("read")
def stocks_summary():
    outlet_id, error = _outlet_scope()
    if error:
        return error
    query = (
        db.session.query(Stock)
        .join(Product, Product.id == Stock.product_id)
        .filter(Product.deleted_at.is_(None))
        .options(joinedload(Stock.outlet))
    )
    if outlet_id:
        query = query.filter(Stock.outlet_id == outlet_id)
    return jsonify({"data": _stock_overview(query.all())})


@api_v1.get("/stocks/movements")
@auth_required
@abilities_required("read")
def stocks_movements():
    outlet_id, error = _outlet_scope()
    if error:
        return error
    query = (
        db.session.query(StockMovement)
        .join(Product, Product.id == StockMovement.product_id)
        .filter(Product.deleted_at.is_(None))
        .options(joinedload(StockMovement.outlet), joinedload(StockMovement.product))
    )
    if outlet_id:
        query = query.filter(StockMovement.outlet_id == outlet_id)
    product_id = request.args.get("product_id", type=int)
    if product_id:
        query = query.filter(StockMovement.product_id == product_id)
    movement_type = request.args.get("type", "")
    if movement_type in ("in", "out", "adjustment"):
        query = query.filter(StockMovement.type == movement_type)
    start, error = _parse_datetime_arg("from")
    if error:
        return error
    if start:
        query = query.filter(StockMovement.occurred_at >= start)
    end, error = _parse_datetime_arg("to")
    if error:
        return error
    if end:
        query = query.filter(StockMovement.occurred_at <= end)
    per_page = min(max(request.args.get("per_page", type=int) or 50, 1), 100)
    page = request.args.get("page", type=int) or 1
    total = query.count()
    rows = (
        query.order_by(StockMovement.occurred_at.desc(), StockMovement.id.desc())
        .offset((page - 1) * per_page)
        .limit(per_page)
        .all()
    )
    return jsonify(paginate_response([movement_resource(row) for row in rows], total, page, per_page))


@api_v1.post("/stocks/movements")
@auth_required
@abilities_required("write")
def stocks_store():
    data = _body()
    errors = {}
    outlet_id = data.get("outlet_id")
    if outlet_id not in (None, ""):
        if not str(outlet_id).isdigit() or not db.session.get(Outlet, int(outlet_id)):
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
    try:
        occurred_at = _parse_datetime(data.get("occurred_at"))
    except ValueError:
        errors["occurred_at"] = ["The occurred_at must be a valid date."]
    if errors:
        return validation_error(errors)

    outlet = _outlet_or_default(outlet_id)
    if outlet is None:
        return validation_error({"outlet_id": ["Belum ada outlet. Jalankan seeder terlebih dahulu."]})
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
    return jsonify({"message": "Pergerakan stok tercatat.", "movement": movement_resource(movement), "stock": stock_resource(stock)}), 201


@api_v1.patch("/stocks/<int:stock_id>")
@auth_required
@abilities_required("write")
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
@auth_required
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
        ).update({"quantity": balance, "updated_at": utcnow()})
    db.session.commit()
    return jsonify({"message": "Saldo stok dihitung ulang.", "series": len(balances)})


@api_v1.get("/transactions")
@auth_required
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
    outlet_id, error = _outlet_scope()
    if error:
        return error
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
@auth_required
@abilities_required("read")
def transactions_show(transaction_id):
    transaction = db.session.get(Transaction, transaction_id)
    if transaction is None:
        return jsonify({"message": "Not Found"}), 404
    return jsonify({"data": transaction_resource(transaction)})


@api_v1.get("/transactions/meta")
@auth_required
@abilities_required("read")
def transactions_meta():
    payments = [
        row[0]
        for row in db.session.query(Transaction.payment_method)
        .distinct()
        .order_by(Transaction.payment_method)
        .all()
    ]
    products = (
        db.session.query(Product)
        .filter(Product.is_active.is_(True), Product.deleted_at.is_(None))
        .order_by(Product.name)
        .all()
    )
    outlets = db.session.query(Outlet).order_by(Outlet.code).all()
    return jsonify(
        {
            "data": {
                "payments": payments,
                "products": [
                    {
                        "id": product.id,
                        "name": product.name,
                        "sku": product.sku,
                        "unit": product.unit,
                        "sell_price": f(product.sell_price),
                    }
                    for product in products
                ],
                "outlets": [outlet_resource(outlet) for outlet in outlets],
            }
        }
    )


@api_v1.post("/transactions")
@auth_required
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
    try:
        occurred_at = _parse_datetime(data.get("occurred_at"))
    except ValueError:
        errors["occurred_at"] = ["The occurred_at must be a valid date."]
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
    return jsonify({"data": transaction_resource(transaction)}), 201


@api_v1.delete("/transactions/<int:transaction_id>")
@auth_required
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


@api_v1.get("/users")
@auth_required
@admin_required
def users_index():
    users = db.session.query(User).order_by(User.name).all()
    return jsonify({"data": [user_resource(user) for user in users]})


@api_v1.post("/users")
@auth_required
@admin_required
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
    now = utcnow()
    user = User(
        name=name,
        email=email,
        password=passlib_bcrypt.using(rounds=current_app.config["BCRYPT_ROUNDS"]).hash(password),
        role=User.ROLE_USER,
        created_at=now,
        updated_at=now,
    )
    db.session.add(user)
    db.session.commit()
    return jsonify({"data": user_resource(user)}), 201


@api_v1.patch("/users/<int:user_id>")
@auth_required
@admin_required
def users_update(user_id):
    user = db.session.get(User, user_id)
    if user is None:
        return jsonify({"message": "Not Found"}), 404
    data = _body()
    errors = {}
    name = str(data.get("name") or "").strip()
    email = str(data.get("email") or "").strip()
    if not name:
        errors["name"] = ["The name field is required."]
    elif len(name) > 255:
        errors["name"] = ["The name field must not be greater than 255 characters."]
    if not email or not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
        errors["email"] = ["The email field must be a valid email address."]
    elif len(email) > 255:
        errors["email"] = ["The email field must not be greater than 255 characters."]
    elif db.session.query(User.id).filter(User.email == email, User.id != user.id).first():
        errors["email"] = ["The email has already been taken."]
    if errors:
        return validation_error(errors)
    user.name = name
    user.email = email
    user.updated_at = utcnow()
    db.session.commit()
    return jsonify({"data": user_resource(user)})


@api_v1.delete("/users/<int:user_id>")
@auth_required
@admin_required
def users_destroy(user_id):
    user = db.session.get(User, user_id)
    if user is None:
        return jsonify({"message": "Not Found"}), 404
    if user.id == g.current_user.id:
        return validation_error({"user": ["Tidak dapat menghapus akun sendiri."]})
    db.session.query(PersonalAccessToken).filter(
        PersonalAccessToken.tokenable_type == "App\\Models\\User",
        PersonalAccessToken.tokenable_id == user.id,
    ).delete(synchronize_session=False)
    db.session.query(PushDevice).filter(PushDevice.user_id == user.id).delete(
        synchronize_session=False
    )
    db.session.delete(user)
    db.session.commit()
    return jsonify({"message": "Akun dihapus."})


@api_v1.patch("/users/<int:user_id>/password")
@auth_required
@admin_required
def users_password(user_id):
    user = db.session.get(User, user_id)
    if user is None:
        return jsonify({"message": "Not Found"}), 404
    password = str(_body().get("password") or "")
    if len(password) < 8:
        return validation_error({"password": ["The password field must be at least 8 characters."]})
    user.password = passlib_bcrypt.using(rounds=current_app.config["BCRYPT_ROUNDS"]).hash(password)
    user.updated_at = utcnow()
    db.session.commit()
    return jsonify({"message": "Kata sandi diperbarui."})


@api_v1.post("/push-devices")
@auth_required
@abilities_required("write")
def push_devices_store():
    data = _body()
    errors = {}
    token = str(data.get("token") or "").strip()
    if not token:
        errors["token"] = ["The token field is required."]
    elif len(token) > 512:
        errors["token"] = ["The token field must not be greater than 512 characters."]
    platform = str(data.get("platform") or "android").strip().lower()
    if platform not in ("android", "ios"):
        errors["platform"] = ["The selected platform is invalid."]
    device_name = data.get("device_name")
    if device_name is not None and len(str(device_name)) > 64:
        errors["device_name"] = ["The device name field must not be greater than 64 characters."]
    if errors:
        return validation_error(errors)

    now = utcnow()
    user_id = g.current_user.id
    device = db.session.query(PushDevice).filter(PushDevice.token == token).first()
    created = device is None
    if device is None:
        device = PushDevice(user_id=user_id, token=token, created_at=now)
        db.session.add(device)
    device.user_id = user_id
    device.platform = platform
    device.device_name = (str(device_name).strip() or None) if device_name not in (None, "") else None
    device.last_seen_at = now
    device.updated_at = now
    db.session.commit()
    return jsonify(
        {
            "message": "Perangkat terdaftar untuk notifikasi.",
            "data": push_device_resource(device),
        }
    ), (201 if created else 200)

@api_v1.delete("/push-devices")
@auth_required
@abilities_required("write")
def push_devices_destroy():
    token = str(_body().get("token") or "").strip()
    if not token:
        return validation_error({"token": ["The token field is required."]})
    db.session.query(PushDevice).filter(
        PushDevice.token == token, PushDevice.user_id == g.current_user.id
    ).delete(synchronize_session=False)
    db.session.commit()
    return jsonify({"message": "Notifikasi dinonaktifkan untuk perangkat ini."})

@api_v1.get("/push-devices")
@auth_required
@admin_required
def push_devices_index():
    devices = (
        db.session.query(PushDevice)
        .options(joinedload(PushDevice.user))
        .order_by(PushDevice.last_seen_at.desc(), PushDevice.id.desc())
        .all()
    )
    return jsonify({"data": [push_device_resource(device) for device in devices]})

def _visible_notifications(user):
    query = db.session.query(Notification)
    if not user.is_admin():
        query = query.filter(
            or_(
                Notification.type.in_((Notification.TYPE_LOW_STOCK, Notification.TYPE_OUT_OF_STOCK)),
                and_(
                    Notification.type == Notification.TYPE_CUSTOM,
                    or_(
                        Notification.target_type == Notification.TARGET_ALL,
                        Notification.target_user_id == user.id,
                    ),
                ),
            )
        )
    return query


def _unread_notifications(user, query=None):
    query = query or _visible_notifications(user)
    read_ids = db.session.query(NotificationRead.notification_id).filter(
        NotificationRead.user_id == user.id
    )
    return query.filter(~Notification.id.in_(read_ids))


@api_v1.get("/notifications")
@auth_required
@abilities_required("read")
def notifications_index():
    query = _visible_notifications(g.current_user)
    type_ = (request.args.get("type") or "").strip()
    if type_ in Notification.TYPES:
        query = query.filter(Notification.type == type_)
    outlet_id, error = _outlet_scope()
    if error:
        return error
    if outlet_id:
        query = query.filter(Notification.outlet_id == outlet_id)
    per_page = min(max(request.args.get("per_page", type=int) or 25, 1), 100)
    page = request.args.get("page", type=int) or 1
    total = query.count()
    rows = (
        query.order_by(Notification.created_at.desc(), Notification.id.desc())
        .offset((page - 1) * per_page)
        .limit(per_page)
        .all()
    )
    read_ids = {
        row[0]
        for row in db.session.query(NotificationRead.notification_id)
        .filter(
            NotificationRead.user_id == g.current_user.id,
            NotificationRead.notification_id.in_([row.id for row in rows]),
        )
        .all()
    }
    payload = paginate_response(
        [notification_resource(row, is_read=row.id in read_ids) for row in rows],
        total,
        page,
        per_page,
    )
    payload["meta"]["unread"] = _unread_notifications(g.current_user).count()
    return jsonify(payload)


@api_v1.post("/notifications/read")
@auth_required
@abilities_required("read")
def notifications_mark_read():
    data = _body()
    user_id = g.current_user.id
    now = utcnow()
    query = _visible_notifications(g.current_user)
    if data.get("all"):
        targets = _unread_notifications(g.current_user, query)
    else:
        raw_ids = data.get("ids")
        if not isinstance(raw_ids, list) or not raw_ids:
            return validation_error({"ids": ["The ids field is required."]})
        ids = []
        for raw in raw_ids:
            if not str(raw).isdigit():
                return validation_error({"ids": ["The ids field is invalid."]})
            ids.append(int(raw))
        targets = _unread_notifications(g.current_user, query.filter(Notification.id.in_(ids)))

    existing = {
        row[0]
        for row in db.session.query(NotificationRead.notification_id)
        .filter(NotificationRead.user_id == user_id)
        .all()
    }
    for notification_id in [row.id for row in targets.all()]:
        if notification_id in existing:
            continue
        db.session.add(
            NotificationRead(
                notification_id=notification_id,
                user_id=user_id,
                read_at=now,
            )
        )
    db.session.commit()
    unread = _unread_notifications(g.current_user).count()
    return jsonify({"message": "Notifikasi ditandai sudah dibaca.", "unread": unread})

@api_v1.post("/notifications")
@auth_required
@admin_required
def notifications_store():
    data = _body()
    errors = {}
    title = str(data.get("title") or "").strip()
    body = str(data.get("body") or "").strip()
    if not title:
        errors["title"] = ["The title field is required."]
    elif len(title) > 120:
        errors["title"] = ["The title field must not be greater than 120 characters."]
    if not body:
        errors["body"] = ["The body field is required."]
    elif len(body) > 500:
        errors["body"] = ["The body field must not be greater than 500 characters."]
    target_type = str(data.get("target_type") or Notification.TARGET_ALL).strip()
    if target_type not in Notification.TARGETS:
        errors["target_type"] = ["The selected target type is invalid."]
    target_user = None
    if target_type == Notification.TARGET_USER:
        raw_user_id = data.get("user_id")
        if not str(raw_user_id or "").isdigit():
            errors["user_id"] = ["The selected user id is invalid."]
        else:
            target_user = db.session.get(User, int(raw_user_id))
            if target_user is None:
                errors["user_id"] = ["The selected user id is invalid."]
    if errors:
        return validation_error(errors)

    notification = Notification(
        type=Notification.TYPE_CUSTOM,
        title=title,
        body=body,
        target_type=target_type,
        target_user_id=target_user.id if target_user else None,
        created_by=g.current_user.id,
        created_at=utcnow(),
        updated_at=utcnow(),
    )
    db.session.add(notification)
    db.session.commit()

    devices_query = db.session.query(PushDevice)
    if target_user is not None:
        devices_query = devices_query.filter(PushDevice.user_id == target_user.id)
    devices = devices_query.all()
    delivery = NotificationService().send_custom(notification, devices)
    return jsonify({"data": notification_resource(notification), "delivery": delivery}), 201

@api_v1.get("/dashboard/summary")
@auth_required
@abilities_required("read")
def dashboard_summary():
    days = request.args.get("days", type=int) or 30
    if days not in DashboardStats.PERIODS:
        days = 30
    outlet_id, error = _outlet_scope()
    if error:
        return error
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

    recent_query = db.session.query(Transaction).options(
        joinedload(Transaction.outlet), selectinload(Transaction.items).joinedload(TransactionItem.product)
    )
    if outlet_id:
        recent_query = recent_query.filter(Transaction.outlet_id == outlet_id)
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
        for row in recent_query.order_by(Transaction.occurred_at.desc()).limit(6)
    ]
    outlets = db.session.query(Outlet).order_by(Outlet.code).all()
    return jsonify(
        {
            "stats": stats,
            "filters": {"days": days, "outlet_id": outlet_id},
            "outlets": [outlet_resource(outlet) for outlet in outlets],
            "recent": recent,
            "sales_forecast": sales_forecast,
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
@auth_required
@abilities_required("read")
def predictions_sales():
    data = request.args
    raw_outlet_id = data.get("outlet_id")
    if raw_outlet_id and str(raw_outlet_id).lower() == "all":
        raw_outlet_id = None
    if raw_outlet_id not in (None, "") and not raw_outlet_id.isdigit():
        return validation_error({"outlet_id": ["The selected outlet id is invalid."]})
    outlet = db.session.get(Outlet, int(raw_outlet_id)) if raw_outlet_id else None
    if raw_outlet_id and outlet is None:
        return validation_error({"outlet_id": ["The selected outlet id is invalid."]})
    horizon = int(data.get("horizon_days") or 7)
    if horizon < 1 or horizon > 14:
        return validation_error({"horizon_days": ["The horizon days must be between 1 and 14."]})
    return _forward_ml(
        "/sales-forecast",
        {"outlet": outlet.code if outlet is not None else None, "horizon_days": horizon},
    )
