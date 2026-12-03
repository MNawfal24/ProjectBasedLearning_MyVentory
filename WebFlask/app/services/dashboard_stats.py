from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP

from sqlalchemy import func

from ..extensions import db
from ..models import Outlet, Product, Stock, StockMovement, Transaction, TransactionItem


def _round(value, places: int = 2) -> float:
    quant = Decimal(1).scaleb(-places)
    return float(Decimal(str(value)).quantize(quant, rounding=ROUND_HALF_UP))


class DashboardStats:
    PERIODS = (7, 30, 90, 365)

    def build(self, days: int = 30, outlet_id: int | None = None) -> dict:
        days = days if days in self.PERIODS else 30
        scope_query = db.session.query(
            func.min(Transaction.business_date), func.max(Transaction.business_date)
        )
        if outlet_id:
            scope_query = scope_query.filter(Transaction.outlet_id == outlet_id)
        first_day, last_day = scope_query.one()
        to = last_day or date.today()
        from_ = to - timedelta(days=days - 1)

        current = self._scope(from_, to, outlet_id)
        previous_from = from_ - timedelta(days=days)
        previous_to = from_ - timedelta(days=1)
        previous = self._scope(previous_from, previous_to, outlet_id)

        daily = self._daily(current)

        return {
            "period": {
                "days": days,
                "from": from_.isoformat(),
                "to": to.isoformat(),
                "previous_from": previous_from.isoformat(),
                "previous_to": previous_to.isoformat(),
            },
            "data_range": {
                "from": first_day.isoformat() if first_day else None,
                "to": last_day.isoformat() if last_day else None,
            },
            "kpis": self._kpis(current, previous),
            "last_sale": self._last_sale(outlet_id),
            "daily": daily,
            "hours": self._by_hour(current),
            "weekdays": self._by_weekday(daily),
            "payments": self._payments(current),
            "top_products": self._top_products(current),
            "low_stock": self._low_stock(outlet_id),
            "inventory": {
                "products": db.session.query(func.count(Product.id)).filter(
                    Product.is_active.is_(True), Product.deleted_at.is_(None)
                ).scalar() or 0,
                "outlets": db.session.query(func.count(Outlet.id)).scalar() or 0,
                "units_on_hand": _round(self._stock_query(outlet_id).with_entities(func.coalesce(func.sum(Stock.quantity), 0)).scalar() or 0),
                "low_stock_count": self._stock_query(outlet_id).filter(Stock.quantity <= Stock.min_quantity).count(),
                "as_of": self.stock_as_of(outlet_id),
            },
        }

    def stock_as_of(self, outlet_id: int | None = None) -> str | None:
        query = db.session.query(func.max(StockMovement.occurred_at))
        if outlet_id:
            query = query.filter(StockMovement.outlet_id == outlet_id)
        latest = query.scalar()
        return latest.date().isoformat() if latest else None

    def _scope(self, from_: date, to: date, outlet_id: int | None):
        query = db.session.query(Transaction).filter(
            Transaction.business_date >= from_, Transaction.business_date <= to
        )
        if outlet_id:
            query = query.filter(Transaction.outlet_id == outlet_id)
        return query

    def _stock_query(self, outlet_id: int | None):
        query = db.session.query(Stock)
        if outlet_id:
            query = query.filter(Stock.outlet_id == outlet_id)
        return query

    def _last_sale(self, outlet_id: int | None) -> dict:
        latest_query = db.session.query(func.max(Transaction.business_date))
        if outlet_id:
            latest_query = latest_query.filter(Transaction.outlet_id == outlet_id)
        latest = latest_query.scalar()
        if not latest:
            return {"date": None, "revenue": 0.0, "transactions": 0}
        query = db.session.query(Transaction).filter(Transaction.business_date == latest)
        if outlet_id:
            query = query.filter(Transaction.outlet_id == outlet_id)
        revenue = query.with_entities(func.coalesce(func.sum(Transaction.net_sales), 0)).scalar() or 0
        count = query.count()
        return {"date": latest.isoformat(), "revenue": _round(revenue), "transactions": count}

    def _totals(self, query) -> dict:
        row = query.with_entities(
            func.count(Transaction.id),
            func.coalesce(func.sum(Transaction.net_sales), 0),
            func.coalesce(func.sum(Transaction.total_items), 0),
        ).one()
        transactions = int(row[0] or 0)
        revenue = float(row[1] or 0)
        items_sold = int(row[2] or 0)
        return {
            "transactions": transactions,
            "revenue": revenue,
            "items_sold": items_sold,
            "average_basket": _round(revenue / transactions) if transactions else 0.0,
        }

    def _kpi(self, value: float, previous: float) -> dict:
        return {
            "value": _round(value),
            "previous": _round(previous),
            "change_pct": _round(((value - previous) / previous) * 100, 1) if previous > 0 else None,
        }

    def _kpis(self, current, previous) -> dict:
        now = self._totals(current)
        before = self._totals(previous)
        return {
            "revenue": self._kpi(now["revenue"], before["revenue"]),
            "transactions": self._kpi(now["transactions"], before["transactions"]),
            "average_basket": self._kpi(now["average_basket"], before["average_basket"]),
            "items_sold": self._kpi(now["items_sold"], before["items_sold"]),
        }

    def _daily(self, query) -> list[dict]:
        rows = query.with_entities(
            Transaction.business_date,
            func.count(Transaction.id),
            func.coalesce(func.sum(Transaction.net_sales), 0),
        ).group_by(Transaction.business_date).order_by(Transaction.business_date).all()
        if not rows:
            return []
        lookup = {row[0]: (int(row[1]), float(row[2])) for row in rows}
        cursor = rows[0][0]
        last = rows[-1][0]
        series = []
        while cursor <= last:
            count, revenue = lookup.get(cursor, (0, 0.0))
            series.append({"date": cursor.isoformat(), "revenue": _round(revenue), "transactions": count})
            cursor += timedelta(days=1)

        window = 7
        for index, point in enumerate(series):
            start = max(0, index - window + 1)
            slice_ = series[start : index + 1]
            point["moving_average"] = _round(sum(item["revenue"] for item in slice_) / len(slice_))
        return series

    def _by_hour(self, query) -> list[dict]:
        rows = query.with_entities(
            Transaction.hour,
            func.count(Transaction.id),
            func.coalesce(func.sum(Transaction.net_sales), 0),
        ).group_by(Transaction.hour).all()
        lookup = {int(row[0]): (int(row[1]), float(row[2])) for row in rows}
        return [
            {
                "hour": hour,
                "transactions": lookup.get(hour, (0, 0.0))[0],
                "revenue": _round(lookup.get(hour, (0, 0.0))[1]),
            }
            for hour in range(24)
        ]

    def _by_weekday(self, daily: list[dict]) -> list[dict]:
        names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
        buckets = {name: {"transactions": 0, "revenue": 0.0} for name in names}
        for point in daily:
            day = date.fromisoformat(point["date"])
            name = names[day.weekday()]
            buckets[name]["transactions"] += point["transactions"]
            buckets[name]["revenue"] += point["revenue"]
        return [
            {"weekday": name, "transactions": bucket["transactions"], "revenue": _round(bucket["revenue"])}
            for name, bucket in buckets.items()
        ]

    def _payments(self, query) -> list[dict]:
        rows = query.with_entities(
            Transaction.payment_method,
            func.count(Transaction.id),
            func.coalesce(func.sum(Transaction.net_sales), 0),
        ).group_by(Transaction.payment_method).order_by(func.count(Transaction.id).desc()).all()
        total = max(1, sum(int(row[1]) for row in rows))
        return [
            {
                "method": row[0],
                "transactions": int(row[1]),
                "revenue": _round(row[2]),
                "share": _round((int(row[1]) / total) * 100, 1),
            }
            for row in rows
        ]

    def _top_products(self, query) -> list[dict]:
        ids = query.with_entities(Transaction.id).subquery()
        rows = (
            db.session.query(
                TransactionItem.product_id,
                func.sum(TransactionItem.quantity),
                func.coalesce(func.sum(TransactionItem.line_revenue), 0),
            )
            .filter(TransactionItem.transaction_id.in_(db.session.query(ids.c.id)))
            .group_by(TransactionItem.product_id)
            .order_by(func.sum(TransactionItem.quantity).desc())
            .limit(8)
            .all()
        )
        products = {
            product.id: product
            for product in db.session.query(Product)
            .filter(Product.id.in_([row[0] for row in rows]))
            .all()
        }
        return [
            {
                "name": products[row[0]].name if row[0] in products else "Unknown",
                "category": products[row[0]].category if row[0] in products else None,
                "quantity": int(row[1] or 0),
                "revenue": _round(row[2]),
            }
            for row in rows
        ]

    def _low_stock(self, outlet_id: int | None) -> list[dict]:
        query = (
            db.session.query(Stock, Outlet, Product)
            .join(Outlet, Outlet.id == Stock.outlet_id)
            .join(Product, Product.id == Stock.product_id)
            .filter(Stock.quantity <= Stock.min_quantity, Product.deleted_at.is_(None))
        )
        if outlet_id:
            query = query.filter(Stock.outlet_id == outlet_id)
        rows = query.order_by(Stock.quantity).limit(8).all()
        return [
            {
                "outlet": outlet.code,
                "product": product.name,
                "unit": product.unit,
                "quantity": _round(stock.quantity),
                "min_quantity": _round(stock.min_quantity),
            }
            for stock, outlet, product in rows
        ]
