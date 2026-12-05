from datetime import datetime, timezone

from flask_login import UserMixin
from werkzeug.security import check_password_hash

from .extensions import db

# Postgres keeps BIGSERIAL; SQLite (used by the test suite) needs plain INTEGER
# to get an auto-incrementing primary key.
ID_TYPE = db.BigInteger().with_variant(db.Integer, "sqlite")


class User(UserMixin, db.Model):
    __tablename__ = "users"

    ROLE_ADMIN = "admin"
    ROLE_USER = "user"

    id = db.Column(ID_TYPE, primary_key=True)
    name = db.Column(db.String(255), nullable=False)
    email = db.Column(db.String(255), nullable=False, unique=True)
    email_verified_at = db.Column(db.DateTime, nullable=True)
    password = db.Column(db.String(255), nullable=False)
    remember_token = db.Column(db.String(100), nullable=True)
    role = db.Column(db.String(16), nullable=False, default=ROLE_USER, index=True)
    created_at = db.Column(db.DateTime, nullable=True)
    updated_at = db.Column(db.DateTime, nullable=True)

    def is_admin(self) -> bool:
        return self.role == self.ROLE_ADMIN

    def verify_password(self, password: str) -> bool:
        from passlib.hash import bcrypt as passlib_bcrypt

        try:
            return passlib_bcrypt.verify(password, self.password)
        except Exception:
            try:
                return check_password_hash(self.password, password)
            except Exception:
                return False


class Outlet(db.Model):
    __tablename__ = "outlets"

    id = db.Column(ID_TYPE, primary_key=True)
    code = db.Column(db.String(32), nullable=False, unique=True)
    name = db.Column(db.String(255), nullable=False)
    city = db.Column(db.String(255), nullable=True)
    created_at = db.Column(db.DateTime, nullable=True)
    updated_at = db.Column(db.DateTime, nullable=True)


class Product(db.Model):
    __tablename__ = "products"

    id = db.Column(ID_TYPE, primary_key=True)
    sku = db.Column(db.String(32), nullable=True, unique=True)
    name = db.Column(db.String(255), nullable=False, unique=True)
    category = db.Column(db.String(48), nullable=True)
    unit = db.Column(db.String(16), nullable=False, default="pcs")
    sell_price = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    buy_price = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    supplier_name = db.Column(db.String(120), nullable=True)
    supplier_phone = db.Column(db.String(20), nullable=True)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=True)
    updated_at = db.Column(db.DateTime, nullable=True)
    deleted_at = db.Column(db.DateTime, nullable=True)


class Stock(db.Model):
    __tablename__ = "stocks"

    id = db.Column(ID_TYPE, primary_key=True)
    outlet_id = db.Column(db.BigInteger, db.ForeignKey("outlets.id", ondelete="CASCADE"), nullable=False)
    product_id = db.Column(db.BigInteger, db.ForeignKey("products.id", ondelete="CASCADE"), nullable=False)
    quantity = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    min_quantity = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    created_at = db.Column(db.DateTime, nullable=True)
    updated_at = db.Column(db.DateTime, nullable=True)

    outlet = db.relationship("Outlet")
    product = db.relationship("Product")
    __table_args__ = (db.UniqueConstraint("outlet_id", "product_id", name="stocks_outlet_id_product_id_unique"),)

    def is_low(self) -> bool:
        return float(self.quantity) <= float(self.min_quantity)


class StockMovement(db.Model):
    __tablename__ = "stock_movements"

    TYPES = ("in", "out", "adjustment", "sale")

    id = db.Column(ID_TYPE, primary_key=True)
    outlet_id = db.Column(db.BigInteger, db.ForeignKey("outlets.id", ondelete="CASCADE"), nullable=False)
    product_id = db.Column(db.BigInteger, db.ForeignKey("products.id", ondelete="CASCADE"), nullable=False)
    type = db.Column(db.String(16), nullable=False)
    quantity = db.Column(db.Numeric(12, 2), nullable=False)
    reference = db.Column(db.String(64), nullable=True)
    note = db.Column(db.String(255), nullable=True)
    occurred_at = db.Column(db.DateTime, nullable=False)
    created_at = db.Column(db.DateTime, nullable=True)
    updated_at = db.Column(db.DateTime, nullable=True)

    outlet = db.relationship("Outlet")
    product = db.relationship("Product")


class Transaction(db.Model):
    __tablename__ = "transactions"

    id = db.Column(ID_TYPE, primary_key=True)
    outlet_id = db.Column(db.BigInteger, db.ForeignKey("outlets.id", ondelete="CASCADE"), nullable=False)
    receipt_number = db.Column(db.String(64), nullable=True, unique=True)
    occurred_at = db.Column(db.DateTime, nullable=False)
    business_date = db.Column(db.Date, nullable=False, index=True)
    hour = db.Column(db.SmallInteger, nullable=False, index=True)
    payment_method = db.Column(db.String(32), nullable=False)
    uses_loyalty_card = db.Column(db.Boolean, nullable=False, default=False)
    net_sales = db.Column(db.Numeric(14, 2), nullable=False, default=0)
    tax = db.Column(db.Numeric(14, 2), nullable=False, default=0)
    total_amount = db.Column(db.Numeric(14, 2), nullable=False, default=0)
    total_items = db.Column(db.SmallInteger, nullable=False, default=0)
    source = db.Column(db.String(16), nullable=False, default="manual")
    note = db.Column(db.String(255), nullable=True)
    created_at = db.Column(db.DateTime, nullable=True)
    updated_at = db.Column(db.DateTime, nullable=True)

    outlet = db.relationship("Outlet")
    items = db.relationship("TransactionItem", back_populates="transaction", lazy="selectin")


class TransactionItem(db.Model):
    __tablename__ = "transaction_items"

    id = db.Column(ID_TYPE, primary_key=True)
    transaction_id = db.Column(
        db.BigInteger, db.ForeignKey("transactions.id", ondelete="CASCADE"), nullable=False
    )
    product_id = db.Column(
        db.BigInteger, db.ForeignKey("products.id", ondelete="RESTRICT"), nullable=False
    )
    quantity = db.Column(db.SmallInteger, nullable=False, default=1)
    line_revenue = db.Column(db.Numeric(14, 2), nullable=False, default=0)
    created_at = db.Column(db.DateTime, nullable=True)
    updated_at = db.Column(db.DateTime, nullable=True)

    transaction = db.relationship("Transaction", back_populates="items")
    product = db.relationship("Product")


class PersonalAccessToken(db.Model):
    __tablename__ = "personal_access_tokens"

    id = db.Column(ID_TYPE, primary_key=True)
    tokenable_type = db.Column(db.String(255), nullable=False)
    tokenable_id = db.Column(db.BigInteger, nullable=False)
    name = db.Column(db.Text, nullable=False)
    token = db.Column(db.String(64), nullable=False, unique=True)
    abilities = db.Column(db.Text, nullable=True)
    last_used_at = db.Column(db.DateTime, nullable=True)
    expires_at = db.Column(db.DateTime, nullable=True, index=True)
    created_at = db.Column(db.DateTime, nullable=True)
    updated_at = db.Column(db.DateTime, nullable=True)

class PushDevice(db.Model):
    __tablename__ = "push_devices"

    id = db.Column(ID_TYPE, primary_key=True)
    user_id = db.Column(
        db.BigInteger, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    token = db.Column(db.String(512), nullable=False, unique=True)
    platform = db.Column(db.String(16), nullable=False, default="android")
    device_name = db.Column(db.String(64), nullable=True)
    last_seen_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=True)
    updated_at = db.Column(db.DateTime, nullable=True)

    user = db.relationship("User")

class Notification(db.Model):
    __tablename__ = "notifications"

    TYPE_LOW_STOCK = "low_stock"
    TYPE_OUT_OF_STOCK = "out_of_stock"
    TYPE_CUSTOM = "custom"
    TYPES = (TYPE_LOW_STOCK, TYPE_OUT_OF_STOCK, TYPE_CUSTOM)

    TARGET_ALL = "all"
    TARGET_USER = "user"
    TARGETS = (TARGET_ALL, TARGET_USER)

    id = db.Column(ID_TYPE, primary_key=True)
    type = db.Column(db.String(24), nullable=False, index=True)
    title = db.Column(db.String(120), nullable=False)
    body = db.Column(db.String(500), nullable=False)
    data = db.Column(db.Text, nullable=True)
    target_type = db.Column(db.String(16), nullable=False, default=TARGET_ALL)
    target_user_id = db.Column(
        db.BigInteger, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    outlet_id = db.Column(
        db.BigInteger, db.ForeignKey("outlets.id", ondelete="SET NULL"), nullable=True
    )
    product_id = db.Column(
        db.BigInteger, db.ForeignKey("products.id", ondelete="SET NULL"), nullable=True
    )
    created_by = db.Column(
        db.BigInteger, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at = db.Column(db.DateTime, nullable=True, index=True)
    updated_at = db.Column(db.DateTime, nullable=True)

    target_user = db.relationship("User", foreign_keys=[target_user_id])
    creator = db.relationship("User", foreign_keys=[created_by])
    outlet = db.relationship("Outlet")
    product = db.relationship("Product")

class NotificationRead(db.Model):
    __tablename__ = "notification_reads"

    id = db.Column(ID_TYPE, primary_key=True)
    notification_id = db.Column(
        db.BigInteger,
        db.ForeignKey("notifications.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id = db.Column(
        db.BigInteger, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    read_at = db.Column(db.DateTime, nullable=True)

    __table_args__ = (
        db.UniqueConstraint("notification_id", "user_id", name="notification_reads_unique"),
    )

def now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)
