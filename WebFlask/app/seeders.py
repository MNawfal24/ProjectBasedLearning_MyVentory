import csv
import re
from datetime import date, datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

from flask import current_app
from passlib.hash import bcrypt as passlib_bcrypt
from sqlalchemy import func

from .extensions import db
from .models import Outlet, Product, Stock, StockMovement, Transaction, TransactionItem, User
from .utils import utcnow


def _round(value, places: int = 2) -> float:
    quant = Decimal(1).scaleb(-places)
    return float(Decimal(str(value)).quantize(quant, rounding=ROUND_HALF_UP))


def _resolve(path: str) -> Path:
    return current_app.config["_RESOLVE"](path)


def _shift_to_today(last_day: str, today: date | None = None) -> timedelta:
    return (today or date.today()) - date.fromisoformat(last_day)


class TransactionImportSeeder:
    CHUNK = 500
    HEADER = [
        "Outlet", "Date", "Time", "NetSales", "Tax", "TotalAmount",
        "ReceiptNumber", "Items", "TotalItem", "PaymentMethod", "UseLoyaltyCard",
    ]

    def run(self, today: date | None = None) -> str | None:
        path = _resolve(current_app.config["SEED_CSV"])
        if not path.is_file():
            raise RuntimeError(f"Dataset tidak ditemukan: {path}")
        if db.session.query(Transaction.id).first():
            return "Transaksi sudah ada, import dilewati."

        summary = self._scan(path)
        shift = _shift_to_today(summary["last_day"], today)
        products = self._create_products(summary["products"])
        outlets = self._create_outlets(summary["outlets"])
        self._import_receipts(path, products, outlets, shift)
        first_day = date.fromisoformat(summary["first_day"]) + shift
        last_day = date.fromisoformat(summary["last_day"]) + shift
        return (
            f"Import selesai: {db.session.query(func.count(Transaction.id)).scalar()} transaksi, "
            f"{len(products)} produk, {len(outlets)} outlet, rentang {first_day} sampai {last_day}."
        )

    def _open(self, path: Path, expected: list[str] | None = None):
        handle = path.open("r", encoding="utf-8-sig", newline="")
        reader = csv.reader(handle)
        header = [column.strip() for column in next(reader, [])]
        expected = expected or self.HEADER
        if header != expected:
            handle.close()
            raise RuntimeError(
                f"Header {path.name} tidak sesuai. Diharapkan: {','.join(expected)}."
            )
        return handle, reader

    def _scan(self, path: Path) -> dict:
        handle, reader = self._open(path)
        products: dict[str, dict] = {}
        outlets: set[str] = set()
        first_day = None
        last_day = None
        try:
            for row in reader:
                if len(row) < 11:
                    continue
                outlet, day, _time, net_sales, _tax, _total, _receipt, items = row[:8]
                outlets.add(outlet)
                first_day = day if first_day is None else min(first_day, day)
                last_day = day if last_day is None else max(last_day, day)
                names = self._names(items)
                for name in names:
                    products.setdefault(name, {"price": None, "priced_at": None})
                if len(names) == 1 and float(net_sales or 0) > 0:
                    name = names[0]
                    stamp = f"{day} 00:00:00"
                    if products[name]["priced_at"] is None or stamp > products[name]["priced_at"]:
                        products[name]["price"] = _round(float(net_sales))
                        products[name]["priced_at"] = stamp
        finally:
            handle.close()
        return {
            "products": products,
            "outlets": sorted(outlets),
            "first_day": first_day,
            "last_day": last_day,
        }

    def _skus(self) -> dict[str, str]:
        path = _resolve(current_app.config["ITEM_MASTER_CSV"])
        if not path.is_file():
            return {}
        handle, reader = self._open(path, ["ItemID", "ProductName"])
        skus = {}
        try:
            for row in reader:
                if len(row) >= 2:
                    skus[row[1].strip()] = row[0].strip()
        finally:
            handle.close()
        return skus

    def _create_products(self, stats: dict[str, dict]) -> dict[str, Product]:
        skus = self._skus()
        products = {}
        now = utcnow()
        for name in sorted(stats):
            product = Product(
                sku=skus.get(name),
                name=name,
                category=None,
                unit="pcs",
                sell_price=stats[name]["price"] or 0,
                buy_price=0,
                is_active=True,
                created_at=now,
                updated_at=now,
            )
            db.session.add(product)
            products[name] = product
        db.session.flush()
        return products

    def _create_outlets(self, codes: list[str]) -> dict[str, Outlet]:
        outlets = {}
        now = utcnow()
        for code in sorted(codes):
            outlet = Outlet(code=code, name=code, created_at=now, updated_at=now)
            db.session.add(outlet)
            outlets[code] = outlet
        db.session.flush()
        return outlets

    def _import_receipts(self, path: Path, products: dict[str, Product], outlets: dict[str, Outlet], shift: timedelta) -> None:
        handle, reader = self._open(path)
        batch = []
        try:
            for row in reader:
                if len(row) < 11:
                    continue
                batch.append(row)
                if len(batch) == self.CHUNK:
                    self._insert_batch(batch, products, outlets, shift)
                    batch = []
            if batch:
                self._insert_batch(batch, products, outlets, shift)
        finally:
            handle.close()

    def _insert_batch(
        self,
        rows: list[list[str]],
        products: dict[str, Product],
        outlets: dict[str, Outlet],
        shift: timedelta,
    ) -> None:
        now = utcnow()
        transactions = []
        lines_by_receipt = {}
        for row in rows:
            outlet_code, day, time, net_sales, tax, total, receipt, items, total_item, payment, loyalty = row[:11]
            names = self._names(items)
            occurred_at = datetime.fromisoformat(f"{day}T{time}") + shift
            transactions.append(
                {
                    "outlet_id": outlets[outlet_code].id,
                    "receipt_number": receipt,
                    "occurred_at": occurred_at,
                    "business_date": date.fromisoformat(day) + shift,
                    "hour": int(time[:2]),
                    "payment_method": payment,
                    "uses_loyalty_card": bool(int(loyalty or 0)),
                    "net_sales": net_sales,
                    "tax": tax,
                    "total_amount": total,
                    "total_items": int(total_item or 0),
                    "source": "import",
                    "created_at": now,
                    "updated_at": now,
                }
            )
            lines_by_receipt[receipt] = {
                "names": names,
                "revenue": _round(float(net_sales) / len(names)),
            }

        db.session.bulk_insert_mappings(Transaction, transactions)
        db.session.flush()
        ids = dict(
            db.session.query(Transaction.receipt_number, Transaction.id)
            .filter(Transaction.receipt_number.in_(lines_by_receipt.keys()))
            .all()
        )
        items = []
        for receipt, line in lines_by_receipt.items():
            for name in line["names"]:
                items.append(
                    {
                        "transaction_id": ids[receipt],
                        "product_id": products[name].id,
                        "quantity": 1,
                        "line_revenue": line["revenue"],
                        "created_at": now,
                        "updated_at": now,
                    }
                )
        db.session.bulk_insert_mappings(TransactionItem, items)
        db.session.commit()

    @staticmethod
    def _names(items: str) -> list[str]:
        return [name.strip() for name in (items or "").split(",") if name.strip()]


class StockImportSeeder:
    CHUNK = 1000
    HEADER = ["Date", "Outlet", "ItemID", "OpeningStock", "StockIn", "StockOut", "ClosingStock", "MinimumStock"]

    def run(self, today: date | None = None) -> str | None:
        path = _resolve(current_app.config["STOCK_CSV"])
        if not path.is_file():
            return f"Stock.csv tidak ditemukan di {path}, stok tidak diimpor."
        if db.session.query(Stock.id).first():
            return "Stok sudah ada, import stok dilewati."

        master = self._master()
        lines = self._lines(path)
        last_day = max(row[0].strip() for rows in lines.values() for row in rows) if lines else None
        shift = _shift_to_today(last_day, today) if last_day else timedelta()
        outlets = {outlet.code: outlet for outlet in db.session.query(Outlet).all()}
        products = {product.name: product for product in db.session.query(Product).all()}
        movements = 0
        rows = 0
        now = utcnow()

        for key, numbers in lines.items():
            outlet_code, item_id = key.split("|", 1)
            outlet = outlets.get(outlet_code)
            if outlet is None:
                raise RuntimeError(f"Outlet '{outlet_code}' tidak ada. Jalankan import transaksi lebih dulu.")
            name = master.get(item_id)
            if name is None:
                raise RuntimeError(f"ItemID '{item_id}' tidak ada di ItemMaster.csv.")
            product = products.get(name)
            if product is None:
                raise RuntimeError(f"Produk '{name}' ({item_id}) tidak ada. Jalankan import transaksi lebih dulu.")

            points = self._points(key, numbers, shift)
            rows += len(points)
            movements += self._write_series(outlet.id, product.id, key, points, now)

        return f"Import stok selesai: {rows} baris, {len(lines)} seri, {movements} pergerakan."

    def _open(self, path: Path):
        handle = path.open("r", encoding="utf-8-sig", newline="")
        reader = csv.reader(handle)
        header = [column.strip() for column in next(reader, [])]
        if header != self.HEADER:
            handle.close()
            raise RuntimeError(
                f"Header {path.name} tidak sesuai. Diharapkan: {','.join(self.HEADER)}."
            )
        return handle, reader

    def _master(self) -> dict[str, str]:
        path = _resolve(current_app.config["ITEM_MASTER_CSV"])
        if not path.is_file():
            raise RuntimeError(f"ItemMaster.csv tidak ditemukan di {path}, stok tidak dapat dipetakan ke produk.")
        handle, reader = self._open_master(path)
        master = {}
        try:
            for row in reader:
                if len(row) >= 2:
                    master[row[0].strip()] = row[1].strip()
        finally:
            handle.close()
        return master

    def _open_master(self, path: Path):
        handle = path.open("r", encoding="utf-8-sig", newline="")
        reader = csv.reader(handle)
        header = [column.strip() for column in next(reader, [])]
        if header != ["ItemID", "ProductName"]:
            handle.close()
            raise RuntimeError(f"Header {path.name} tidak sesuai. Diharapkan: ItemID,ProductName.")
        return handle, reader

    def _lines(self, path: Path) -> dict[str, list[list[str]]]:
        handle, reader = self._open(path)
        lines: dict[str, list[list[str]]] = {}
        try:
            for row in reader:
                if len(row) < 8:
                    raise RuntimeError("Baris tidak memuat 8 kolom.")
                lines.setdefault(f"{row[1]}|{row[2]}", []).append(row)
        finally:
            handle.close()
        return lines

    def _points(self, key: str, rows: list[list[str]], shift: timedelta) -> list[tuple]:
        points = []
        for row in rows:
            raw_day = row[0].strip()
            if not re.match(r"^\d{4}-\d{2}-\d{2}$", raw_day):
                raise RuntimeError(f"Tanggal '{raw_day}' pada {key} bukan format YYYY-MM-DD.")
            day = (date.fromisoformat(raw_day) + shift).isoformat()
            points.append(
                (
                    day,
                    float(row[3] or 0),
                    float(row[4] or 0),
                    float(row[5] or 0),
                    float(row[6] or 0),
                    float(row[7] or 0),
                )
            )
        points.sort(key=lambda point: point[0])
        return points

    def _write_series(self, outlet_id: int, product_id: int, key: str, points: list[tuple], now: datetime) -> int:
        self._assert_series(key, points)
        movements = []
        first = points[0]
        if first[1] > 0:
            movements.append(self._movement(outlet_id, product_id, "in", first[1], first[0], "opening", now))
        for day, _opening, stock_in, stock_out, _closing, _minimum in points:
            if stock_in > 0:
                movements.append(self._movement(outlet_id, product_id, "in", stock_in, day, "stock-in", now))
            if stock_out > 0:
                movements.append(self._movement(outlet_id, product_id, "out", -stock_out, day, "stock-out", now))

        for start in range(0, len(movements), self.CHUNK):
            db.session.bulk_insert_mappings(StockMovement, movements[start : start + self.CHUNK])
        db.session.flush()

        last = points[-1]
        balance = db.session.query(func.coalesce(func.sum(StockMovement.quantity), 0)).filter(
            StockMovement.outlet_id == outlet_id,
            StockMovement.product_id == product_id,
        ).scalar() or 0
        if abs(float(balance) - last[4]) > 0.01:
            raise RuntimeError(
                f"Saldo {key} tidak cocok: pergerakan {float(balance):.2f}, ClosingStock {last[4]:.2f}."
            )

        db.session.add(
            Stock(
                outlet_id=outlet_id,
                product_id=product_id,
                quantity=last[4],
                min_quantity=last[5],
                created_at=now,
                updated_at=now,
            )
        )
        db.session.flush()
        return len(movements)

    def _assert_series(self, key: str, points: list[tuple]) -> None:
        previous = None
        for day, opening, stock_in, stock_out, closing, minimum in points:
            label = f"{key} @ {day}"
            if min(opening, stock_in, stock_out, closing) < 0:
                raise RuntimeError(f"Nilai negatif pada {label}.")
            if minimum < 0:
                raise RuntimeError(f"MinimumStock negatif pada {label}.")
            if abs(opening + stock_in - stock_out - closing) > 0.01:
                raise RuntimeError(
                    f"OpeningStock + StockIn - StockOut != ClosingStock pada {label} "
                    f"({opening:.2f} + {stock_in:.2f} - {stock_out:.2f} != {closing:.2f})."
                )
            if previous is not None:
                if day == previous[0]:
                    raise RuntimeError(f"Tanggal ganda pada {label}.")
                if abs(opening - previous[4]) > 0.01:
                    raise RuntimeError(
                        f"OpeningStock {label} ({opening:.2f}) tidak sama dengan "
                        f"ClosingStock hari sebelumnya ({previous[4]:.2f})."
                    )
            previous = (day, opening, stock_in, stock_out, closing, minimum)

    @staticmethod
    def _movement(outlet_id: int, product_id: int, type_: str, quantity: float, day: str, reference: str, now: datetime) -> dict:
        return {
            "outlet_id": outlet_id,
            "product_id": product_id,
            "type": type_,
            "quantity": quantity,
            "reference": reference,
            "note": None,
            "occurred_at": datetime.fromisoformat(f"{day}T00:00:00"),
            "created_at": now,
            "updated_at": now,
        }


def seed_admin() -> None:
    email = current_app.config["MYVENTORY_ADMIN_EMAIL"]
    user = db.session.query(User).filter(User.email == email).first()
    password = current_app.config["MYVENTORY_ADMIN_PASSWORD"]
    hashed = passlib_bcrypt.using(rounds=current_app.config["BCRYPT_ROUNDS"]).hash(password)
    if user is None:
        user = User(
            name=current_app.config["MYVENTORY_ADMIN_NAME"],
            email=email,
            password=hashed,
            role=User.ROLE_ADMIN,
            created_at=utcnow(),
            updated_at=utcnow(),
        )
        db.session.add(user)
    else:
        user.name = current_app.config["MYVENTORY_ADMIN_NAME"]
        user.password = hashed
        user.role = User.ROLE_ADMIN
        user.updated_at = utcnow()
    db.session.commit()


def seed_all() -> list[str]:
    messages = []
    today = date.today()
    tx_message = TransactionImportSeeder().run(today=today)
    if tx_message:
        messages.append(tx_message)
    stock_message = StockImportSeeder().run(today=today)
    if stock_message:
        messages.append(stock_message)
    seed_admin()
    messages.append("Seeder admin selesai.")
    return messages
