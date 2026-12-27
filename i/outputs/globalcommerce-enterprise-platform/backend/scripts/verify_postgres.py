"""Concurrency acceptance checks. Refuses every non-test database."""
import json
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from fastapi import HTTPException
from sqlalchemy import create_engine, select
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker
from app.database import Base
from app.models import Customer, InventoryBalance, Order, Product, ShipmentStatus, User
from app.schemas import OrderCreate
from app.seed import seed_database
from app.services.orders import advance_shipment, cancel_order, create_order

url = os.environ["TEST_DATABASE_URL"]
parsed = make_url(url)
if not parsed.database or not parsed.database.startswith("globalcommerce_test_"):
    raise SystemExit("Refusing a database without the globalcommerce_test_ prefix")
engine = create_engine(url)
Base.metadata.create_all(engine)
factory = sessionmaker(engine, autoflush=False, expire_on_commit=False)
with factory() as db:
    if db.scalar(select(User.id).limit(1)):
        raise SystemExit("Test database must be empty. Use a new test database.")
    seed_database(db)
    admin_id = db.scalar(select(User.id).where(User.email == "admin@globalcommerce.local"))
    customer = db.scalar(select(Customer))
    customer_id = customer.id
    product_id = db.scalar(select(Product.id))
    balances = list(db.scalars(select(InventoryBalance).where(InventoryBalance.product_id == product_id)))
    for i, balance in enumerate(balances):
        balance.on_hand = 10 if i == 0 else 0
    db.commit()


def order_request(key, quantity=2):
    return OrderCreate(customer_id=customer_id, destination_country="GB", currency="GBP",
        idempotency_key=key, items=[{"product_id": product_id, "quantity": quantity}])


def place(key):
    with factory() as db:
        try:
            return {"status": 201, "id": create_order(db, order_request(key), db.get(User, admin_id)).id}
        except HTTPException as exc:
            db.rollback()
            return {"status": exc.status_code}


with ThreadPoolExecutor(max_workers=8) as pool:
    duplicate = list(pool.map(place, ["concurrent-same-request"]*8))
assert all(r["status"] == 201 for r in duplicate), duplicate
assert len({r["id"] for r in duplicate}) == 1
with ThreadPoolExecutor(max_workers=8) as pool:
    competition = list(pool.map(place, [f"concurrent-stock-{i}" for i in range(8)]))
assert sum(r["status"] == 201 for r in competition) == 4, competition
assert sum(r["status"] == 409 for r in competition) == 4
with factory() as db:
    balances = list(db.scalars(select(InventoryBalance).where(InventoryBalance.product_id == product_id)))
    assert sum(b.reserved for b in balances) == 10
    order = db.get(Order, duplicate[0]["id"])
    shipment_id = order.shipment.id
for status in [ShipmentStatus.PICKED, ShipmentStatus.IN_TRANSIT, ShipmentStatus.CUSTOMS, ShipmentStatus.OUT_FOR_DELIVERY]:
    with factory() as db:
        advance_shipment(db, shipment_id, status, "Test checkpoint", "Concurrent acceptance setup", db.get(User, admin_id))


def deliver(_):
    with factory() as db:
        try:
            advance_shipment(db, shipment_id, ShipmentStatus.DELIVERED, "GB", "Concurrent delivery", db.get(User, admin_id))
            return 200
        except HTTPException as exc:
            db.rollback()
            return exc.status_code


with ThreadPoolExecutor(max_workers=6) as pool:
    deliveries = list(pool.map(deliver, range(6)))
assert deliveries.count(200) == 1 and deliveries.count(409) == 5, deliveries
with factory() as db:
    balances = list(db.scalars(select(InventoryBalance).where(InventoryBalance.product_id == product_id)))
    assert sum(b.on_hand for b in balances) == 8
    assert sum(b.reserved for b in balances) == 8
    assert all(b.on_hand >= b.reserved >= 0 for b in balances)
report = dict(checked_at=datetime.now(timezone.utc).isoformat(), database=parsed.database,
    engine="PostgreSQL", status="passed", checks={"eight_duplicate_requests_one_order": duplicate,
    "competing_orders_no_overselling": competition, "six_deliveries_one_stock_deduction": deliveries,
    "final_on_hand": 8, "final_reserved": 8})
output = Path(os.environ.get("VERIFICATION_REPORT", "/reports/postgres-concurrency.json"))
output.write_text(json.dumps(report, indent=2), encoding="utf-8")
print(json.dumps(report, indent=2))
