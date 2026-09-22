import math
import random
from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (
    Category, Customer, InventoryBalance, Merchant, MerchantStatus, Product, Role,
    SalesHistory, User, Warehouse,
)
from app.security import hash_password


def seed_database(db: Session) -> None:
    if db.scalar(select(func.count(User.id))) > 0:
        return

    admin = User(email="admin@globalcommerce.local", full_name="Jawad Ahmad", hashed_password=hash_password("Admin123!"), role=Role.ADMIN)
    merchant_user = User(email="merchant@globalcommerce.local", full_name="Aisha Khan", hashed_password=hash_password("Merchant123!"), role=Role.MERCHANT)
    customer_user = User(email="customer@globalcommerce.local", full_name="Daniel Reed", hashed_password=hash_password("Customer123!"), role=Role.CUSTOMER)
    db.add_all([admin, merchant_user, customer_user])
    db.flush()

    merchant = Merchant(user_id=merchant_user.id, company_name="NovaTech Trading", country_code="AE", status=MerchantStatus.VERIFIED, verification_notes="Demo merchant verified against simulated records.")
    customer = Customer(user_id=customer_user.id, display_name="Daniel Reed", country_code="GB", preferred_currency="GBP")
    categories = [Category(name="Electronics"), Category(name="Home & Living"), Category(name="Wearables")]
    warehouses = [
        Warehouse(code="DXB-01", name="Dubai Regional Fulfilment Centre", city="Dubai", country_code="AE", capacity_units=5000),
        Warehouse(code="LON-01", name="London Fulfilment Centre", city="London", country_code="GB", capacity_units=4000),
        Warehouse(code="KHI-01", name="Karachi Fulfilment Centre", city="Karachi", country_code="PK", capacity_units=3500),
    ]
    db.add_all([merchant, customer, *categories, *warehouses])
    db.flush()

    products = [
        Product(sku="NT-NOISE-01", name="Adaptive Noise-Cancelling Headphones", merchant_id=merchant.id, category_id=categories[0].id, unit_price_usd=149.0, weight_kg=0.45, hs_code="8518.30"),
        Product(sku="NT-WATCH-02", name="Pulse Pro Smart Watch", merchant_id=merchant.id, category_id=categories[2].id, unit_price_usd=219.0, weight_kg=0.18, hs_code="8517.62"),
        Product(sku="NT-HUB-03", name="Connected Home Control Hub", merchant_id=merchant.id, category_id=categories[1].id, unit_price_usd=89.0, weight_kg=0.32, hs_code="8517.69"),
    ]
    db.add_all(products)
    db.flush()

    starting_stock = [[120, 68, 90], [75, 34, 62], [180, 110, 95]]
    for p_index, product in enumerate(products):
        for w_index, warehouse in enumerate(warehouses):
            db.add(InventoryBalance(product_id=product.id, warehouse_id=warehouse.id, on_hand=starting_stock[p_index][w_index], reserved=0, reorder_point=40))

    random.seed(42)
    start = date.today() - timedelta(days=119)
    for p_index, product in enumerate(products):
        for w_index, warehouse in enumerate(warehouses):
            base = 5 + p_index * 2 + w_index
            for offset in range(120):
                trend = offset * (0.025 + p_index * 0.006)
                weekly = 2.2 * math.sin(2 * math.pi * offset / 7)
                noise = random.uniform(-1.6, 1.6)
                quantity = max(0, round(base + trend + weekly + noise))
                db.add(SalesHistory(product_id=product.id, warehouse_id=warehouse.id, sale_date=start + timedelta(days=offset), quantity=quantity))
    db.commit()

