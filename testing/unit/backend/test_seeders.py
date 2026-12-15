from datetime import date


def _write_seed_files(tmp_path):
    tx = tmp_path / "Transactions.csv"
    tx.write_text(
        "Outlet,Date,Time,NetSales,Tax,TotalAmount,ReceiptNumber,Items,TotalItem,PaymentMethod,UseLoyaltyCard\n"
        "SHOP001,2025-01-02,10:15:00,10000,1100,11100,R1,Kopi,1,Cash,0\n",
        encoding="utf-8",
    )
    stock = tmp_path / "Stock.csv"
    stock.write_text(
        "Date,Outlet,ItemID,OpeningStock,StockIn,StockOut,ClosingStock,MinimumStock\n"
        "2025-01-02,SHOP001,P1,5,0,0,5,1\n",
        encoding="utf-8",
    )
    master = tmp_path / "ItemMaster.csv"
    master.write_text("ItemID,ProductName\nP1,Kopi\n", encoding="utf-8")
    return tx, stock, master


def test_seeders_shift_dates_to_today(db_ctx, flask_app, monkeypatch, tmp_path):
    from app.models import Stock, StockMovement, Transaction
    from app.seeders import StockImportSeeder, TransactionImportSeeder

    tx, stock, master = _write_seed_files(tmp_path)
    monkeypatch.setitem(flask_app.config, "SEED_CSV", str(tx))
    monkeypatch.setitem(flask_app.config, "STOCK_CSV", str(stock))
    monkeypatch.setitem(flask_app.config, "ITEM_MASTER_CSV", str(master))

    today = date(2025, 1, 12)
    message = TransactionImportSeeder().run(today=today)
    StockImportSeeder().run(today=today)

    transaction = db_ctx.session.query(Transaction).one()
    movement = db_ctx.session.query(StockMovement).one()
    assert transaction.business_date == date(2025, 1, 12)
    assert transaction.occurred_at.date() == date(2025, 1, 12)
    assert transaction.occurred_at.hour == 10
    assert movement.occurred_at.date() == date(2025, 1, 12)
    assert float(db_ctx.session.query(Stock).one().quantity) == 5
    assert "2025-01-12 sampai 2025-01-12" in message
