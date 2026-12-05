from datetime import datetime

from sqlalchemy import func

from ..extensions import db
from ..models import Outlet, Product, Stock, StockMovement


class StockLedger:
    def record(
        self,
        outlet: Outlet,
        product: Product,
        type_: str,
        quantity: float,
        reference: str | None = None,
        note: str | None = None,
        occurred_at: datetime | None = None,
    ) -> StockMovement:
        stock = self.stock_row(outlet, product)
        previous_quantity = float(stock.quantity)
        previous_minimum = float(stock.min_quantity)

        movement = StockMovement(
            outlet_id=outlet.id,
            product_id=product.id,
            type=type_,
            quantity=self._signed(type_, quantity),
            reference=reference,
            note=note,
            occurred_at=occurred_at or datetime.utcnow(),
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
        )
        db.session.add(movement)
        db.session.flush()
        self.refresh_balance(outlet, product)
        self._notify(stock, previous_quantity, previous_minimum)
        return movement

    def set_minimum(self, outlet: Outlet, product: Product, minimum: float) -> Stock:
        stock = self.stock_row(outlet, product)
        previous_quantity = float(stock.quantity)
        previous_minimum = float(stock.min_quantity)
        stock.min_quantity = minimum
        stock.updated_at = datetime.utcnow()
        db.session.flush()
        self._notify(stock, previous_quantity, previous_minimum)
        return stock

    @staticmethod
    def _notify(stock: Stock, previous_quantity: float, previous_minimum: float) -> None:
        from .notifications import NotificationService

        NotificationService().queue_stock_transition(
            stock, previous_quantity, previous_minimum
        )

    def refresh_balance(self, outlet: Outlet, product: Product) -> Stock:
        stock = self.stock_row(outlet, product)
        balance = db.session.query(func.coalesce(func.sum(StockMovement.quantity), 0)).filter(
            StockMovement.outlet_id == outlet.id,
            StockMovement.product_id == product.id,
        ).scalar() or 0
        stock.quantity = balance
        stock.updated_at = datetime.utcnow()
        db.session.flush()
        return stock

    def stock_row(self, outlet: Outlet, product: Product) -> Stock:
        stock = db.session.query(Stock).filter(
            Stock.outlet_id == outlet.id, Stock.product_id == product.id
        ).first()
        if stock is None:
            stock = Stock(
                outlet_id=outlet.id,
                product_id=product.id,
                quantity=0,
                min_quantity=0,
                created_at=datetime.utcnow(),
                updated_at=datetime.utcnow(),
            )
            db.session.add(stock)
            db.session.flush()
        return stock

    @staticmethod
    def _signed(type_: str, quantity: float) -> float:
        if type_ in {"out", "sale"}:
            return -abs(quantity)
        if type_ == "in":
            return abs(quantity)
        return quantity
