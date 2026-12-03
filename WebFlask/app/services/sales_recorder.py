from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP

from ..extensions import db
from ..models import Outlet, Product, StockMovement, Transaction, TransactionItem
from ..utils import validation_error
from .stock_ledger import StockLedger


def _round(value, places: int = 2) -> float:
    quant = Decimal(1).scaleb(-places)
    return float(Decimal(str(value)).quantize(quant, rounding=ROUND_HALF_UP))


class SalesRecorder:
    TAX_RATE = 0.11

    def __init__(self, ledger: StockLedger | None = None):
        self.ledger = ledger or StockLedger()

    def record(
        self,
        outlet: Outlet,
        lines: list[dict],
        occurred_at: datetime | None = None,
        payment_method: str = "Cash",
        uses_loyalty_card: bool = False,
        source: str = "manual",
        note: str | None = None,
    ) -> Transaction:
        occurred_at = occurred_at or datetime.utcnow()
        product_ids = [int(line["product_id"]) for line in lines]
        products = {
            product.id: product
            for product in db.session.query(Product).filter(Product.id.in_(product_ids)).all()
        }

        rows = []
        net_sales = 0.0
        total_items = 0
        for line in lines:
            product = products.get(int(line["product_id"]))
            if product is None:
                return validation_error({"items": ["Produk pada baris penjualan tidak ditemukan."]})
            quantity = int(line["quantity"])
            line_revenue = _round(float(product.sell_price) * quantity)
            net_sales += line_revenue
            total_items += quantity
            rows.append((product, quantity, line_revenue))

        tax = _round(net_sales * self.TAX_RATE)

        transaction = Transaction(
            outlet_id=outlet.id,
            occurred_at=occurred_at,
            business_date=occurred_at.date(),
            hour=occurred_at.hour,
            payment_method=payment_method,
            uses_loyalty_card=uses_loyalty_card,
            net_sales=_round(net_sales),
            tax=tax,
            total_amount=_round(net_sales + tax),
            total_items=total_items,
            source=source,
            note=note,
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
        )
        db.session.add(transaction)
        db.session.flush()

        for product, quantity, line_revenue in rows:
            db.session.add(
                TransactionItem(
                    transaction_id=transaction.id,
                    product_id=product.id,
                    quantity=quantity,
                    line_revenue=line_revenue,
                    created_at=datetime.utcnow(),
                    updated_at=datetime.utcnow(),
                )
            )
            if source == "manual":
                self.ledger.record(
                    outlet,
                    product,
                    "sale",
                    quantity,
                    f"receipt:{transaction.id}",
                    None,
                    occurred_at,
                )
        return transaction

    @staticmethod
    def void(transaction: Transaction) -> None:
        ledger = StockLedger()
        movements = db.session.query(StockMovement).filter(
            StockMovement.reference == f"receipt:{transaction.id}",
            StockMovement.type == "sale",
        ).all()
        for movement in movements:
            outlet = db.session.get(Outlet, movement.outlet_id)
            product = db.session.get(Product, movement.product_id)
            if outlet and product:
                ledger.record(
                    outlet,
                    product,
                    "in",
                    abs(float(movement.quantity)),
                    f"void:{transaction.id}",
                    "Pembatalan transaksi.",
                )
        db.session.delete(transaction)
