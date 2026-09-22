"""Small, audited administration and reporting surface for the local capstone."""
import csv
import io
import json
from datetime import datetime, timezone
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.database import get_db
from app.models import (AuditLog, Category, Customer, ForecastEvaluation, InventoryBalance,
    Merchant, MovementType, Order, OrderStatus, Product, Role, Shipment, ShipmentStatus,
    StockMovement, User, Warehouse)
from app.schemas import (AccountUpdate, CategoryInput, CategoryOut, CustomerCreate,
    CustomerOut, CustomerUpdate, InventoryAdjust, InventoryOut, ProductOut, ProductUpdate,
    StaffCreate, UserOut, WarehouseInput, WarehouseOut)
from app.security import get_current_user, hash_password, require_roles
from app.access import product_access

router = APIRouter(prefix="/api/v1")
Db = Annotated[Session, Depends(get_db)]
Admin = Annotated[User, Depends(require_roles(Role.ADMIN))]
Staff = Annotated[User, Depends(require_roles(Role.ADMIN, Role.WAREHOUSE, Role.LOGISTICS, Role.ANALYST))]
StockStaff = Annotated[User, Depends(require_roles(Role.ADMIN, Role.WAREHOUSE))]
CatalogStaff = Annotated[User, Depends(require_roles(Role.ADMIN, Role.MERCHANT))]
Authenticated = Annotated[User, Depends(get_current_user)]


def audit(db, user, action, entity, details=""):
    db.add(AuditLog(actor_id=user.id, action=action, entity_type=entity.__tablename__,
                    entity_id=entity.id, details=details))


def new_account(db, email, password, name, role):
    email = email.strip().lower()
    if db.scalar(select(User.id).where(func.lower(User.email) == email)):
        raise HTTPException(409, "Email already registered")
    user = User(email=email, full_name=name.strip(), hashed_password=hash_password(password), role=role)
    db.add(user)
    db.flush()
    return user


@router.post("/customers", response_model=CustomerOut, status_code=201, tags=["Marketplace"])
def register_customer(payload: CustomerCreate, db: Db, actor: Admin):
    user = new_account(db, payload.email, payload.password, payload.display_name, Role.CUSTOMER)
    user.is_active = payload.is_active
    customer = Customer(user_id=user.id, display_name=payload.display_name.strip(),
                        country_code=payload.country_code.upper(), preferred_currency=payload.preferred_currency)
    db.add(customer)
    db.flush()
    audit(db, actor, "customer.register", customer)
    db.commit()
    return customer


@router.patch("/customers/{customer_id}", response_model=CustomerOut, tags=["Marketplace"])
def edit_customer(customer_id: str, payload: CustomerUpdate, db: Db, actor: Admin):
    customer = db.get(Customer, customer_id)
    if not customer:
        raise HTTPException(404, "Customer not found")
    customer.display_name = payload.display_name.strip()
    customer.country_code = payload.country_code.upper()
    customer.preferred_currency = payload.preferred_currency
    if customer.user:
        customer.user.full_name = customer.display_name
        customer.user.is_active = payload.is_active
    elif not payload.is_active:
        raise HTTPException(409, "This legacy customer has no linked login to deactivate")
    audit(db, actor, "customer.update", customer, f"active={payload.is_active}")
    db.commit()
    return customer


@router.get("/admin/accounts", response_model=list[UserOut], tags=["Administration"])
def accounts(db: Db, _: Admin):
    return list(db.scalars(select(User).order_by(User.full_name)))


@router.post("/admin/accounts", response_model=UserOut, status_code=201, tags=["Administration"])
def create_staff(payload: StaffCreate, db: Db, actor: Admin):
    if payload.role in {Role.CUSTOMER, Role.MERCHANT}:
        raise HTTPException(422, "Use customer or merchant registration to create a linked account")
    user = new_account(db, payload.email, payload.password, payload.full_name, payload.role)
    audit(db, actor, "account.register", user, payload.role.value)
    db.commit()
    return user


@router.patch("/admin/accounts/{user_id}", response_model=UserOut, tags=["Administration"])
def edit_account(user_id: str, payload: AccountUpdate, db: Db, actor: Admin):
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(404, "Account not found")
    if user.id == actor.id and not payload.is_active:
        raise HTTPException(409, "You cannot deactivate your own administrator account")
    user.full_name, user.is_active = payload.full_name.strip(), payload.is_active
    audit(db, actor, "account.update", user, f"active={user.is_active}")
    db.commit()
    return user


@router.get("/catalog/categories", response_model=list[CategoryOut], tags=["Catalogue"])
def categories(db: Db, _: Authenticated):
    return list(db.scalars(select(Category).order_by(Category.name)))


def category_name(db, name, exclude=None):
    name = name.strip()
    if len(name) < 2:
        raise HTTPException(422, "Category name must contain at least two characters")
    query = select(Category.id).where(func.lower(Category.name) == name.lower())
    if exclude:
        query = query.where(Category.id != exclude)
    if db.scalar(query):
        raise HTTPException(409, "Category already exists")
    return name


@router.post("/catalog/categories", response_model=CategoryOut, status_code=201, tags=["Catalogue"])
def create_category(payload: CategoryInput, db: Db, actor: Admin):
    category = Category(name=category_name(db, payload.name))
    db.add(category)
    db.flush()
    audit(db, actor, "category.create", category, category.name)
    db.commit()
    return category


@router.patch("/catalog/categories/{category_id}", response_model=CategoryOut, tags=["Catalogue"])
def edit_category(category_id: str, payload: CategoryInput, db: Db, actor: Admin):
    category = db.get(Category, category_id)
    if not category:
        raise HTTPException(404, "Category not found")
    category.name = category_name(db, payload.name, category_id)
    audit(db, actor, "category.rename", category, category.name)
    db.commit()
    return category


def validate_product(db, payload, actor, current_id=None):
    merchant, category = db.get(Merchant, payload.merchant_id), db.get(Category, payload.category_id)
    if not merchant or not category:
        raise HTTPException(404, "Merchant or category not found")
    if actor.role == Role.MERCHANT and merchant.user_id != actor.id:
        raise HTTPException(403, "You can only manage your own catalogue")
    duplicate = db.scalar(select(Product).where(func.upper(Product.sku) == payload.sku.strip().upper()))
    if duplicate and duplicate.id != current_id:
        raise HTTPException(409, "SKU already exists")


@router.patch("/catalog/products/{product_id}", response_model=ProductOut, tags=["Catalogue"])
def edit_product(product_id: str, payload: ProductUpdate, db: Db, actor: CatalogStaff):
    product = db.get(Product, product_id)
    if not product:
        raise HTTPException(404, "Product not found")
    product_access(db, actor, product)
    validate_product(db, payload, actor, product_id)
    for key, value in payload.model_dump().items():
        setattr(product, key, value)
    product.sku = product.sku.strip().upper()
    audit(db, actor, "product.update", product, f"active={product.active}")
    db.commit()
    return product


@router.post("/inventory/warehouses", response_model=WarehouseOut, status_code=201, tags=["Inventory"])
def create_warehouse(payload: WarehouseInput, db: Db, actor: Admin):
    if db.scalar(select(Warehouse.id).where(Warehouse.code == payload.code.strip().upper())):
        raise HTTPException(409, "Warehouse code already exists")
    values = payload.model_dump()
    values.update(code=payload.code.strip().upper(), country_code=payload.country_code.upper())
    warehouse = Warehouse(**values)
    db.add(warehouse)
    db.flush()
    audit(db, actor, "warehouse.create", warehouse)
    db.commit()
    return warehouse


@router.patch("/inventory/warehouses/{warehouse_id}", response_model=WarehouseOut, tags=["Inventory"])
def edit_warehouse(warehouse_id: str, payload: WarehouseInput, db: Db, actor: Admin):
    warehouse = db.scalar(select(Warehouse).where(Warehouse.id == warehouse_id).with_for_update())
    if not warehouse:
        raise HTTPException(404, "Warehouse not found")
    duplicate = db.scalar(select(Warehouse.id).where(Warehouse.code == payload.code.strip().upper(), Warehouse.id != warehouse_id))
    if duplicate:
        raise HTTPException(409, "Warehouse code already exists")
    total = db.scalar(select(func.sum(InventoryBalance.on_hand)).where(InventoryBalance.warehouse_id == warehouse_id)) or 0
    if payload.capacity_units < total:
        raise HTTPException(409, "Capacity cannot be lower than current on-hand stock")
    for key, value in payload.model_dump().items():
        setattr(warehouse, key, value)
    warehouse.code, warehouse.country_code = payload.code.strip().upper(), payload.country_code.upper()
    audit(db, actor, "warehouse.update", warehouse)
    db.commit()
    return warehouse


@router.patch("/inventory/balances/{balance_id}", response_model=InventoryOut, tags=["Inventory"])
def adjust_inventory(balance_id: str, payload: InventoryAdjust, db: Db, actor: StockStaff):
    existing = db.get(InventoryBalance, balance_id)
    if not existing:
        raise HTTPException(404, "Inventory balance not found")
    warehouse = db.scalar(select(Warehouse).where(Warehouse.id == existing.warehouse_id).with_for_update())
    balance = db.scalar(select(InventoryBalance).where(InventoryBalance.id == balance_id)
                        .with_for_update().execution_options(populate_existing=True))
    if payload.on_hand < balance.reserved:
        raise HTTPException(409, "On-hand units cannot be lower than reserved units")
    total = db.scalar(select(func.sum(InventoryBalance.on_hand)).where(InventoryBalance.warehouse_id == warehouse.id)) or 0
    delta = payload.on_hand - balance.on_hand
    if total + delta > warehouse.capacity_units:
        raise HTTPException(409, "Adjustment exceeds warehouse capacity")
    balance.on_hand, balance.reorder_point = payload.on_hand, payload.reorder_point
    db.add(StockMovement(inventory_id=balance.id, movement_type=MovementType.ADJUSTMENT,
                         quantity=delta, reference=payload.reason))
    audit(db, actor, "inventory.adjust", balance, f"delta={delta}; {payload.reason}")
    db.commit()
    return balance


def report_data(db):
    balances = list(db.scalars(select(InventoryBalance).options(selectinload(InventoryBalance.product), selectinload(InventoryBalance.warehouse))))
    orders = list(db.scalars(select(Order).options(selectinload(Order.items), selectinload(Order.shipment).selectinload(Shipment.events))))
    live_orders = [o for o in orders if o.status != OrderStatus.CANCELLED]
    warehouses = []
    for w in db.scalars(select(Warehouse).order_by(Warehouse.code)):
        rows = [b for b in balances if b.warehouse_id == w.id]
        on_hand, reserved = sum(b.on_hand for b in rows), sum(b.reserved for b in rows)
        warehouses.append(dict(warehouse=w.code, capacity_units=w.capacity_units, on_hand=on_hand,
            reserved=reserved, available=on_hand-reserved, utilization_percent=round(on_hand/w.capacity_units*100, 2)))
    inventory = [dict(sku=b.product.sku, product=b.product.name, warehouse=b.warehouse.code,
        on_hand=b.on_hand, reserved=b.reserved, available=b.available, reorder_point=b.reorder_point,
        low_stock=b.available <= b.reorder_point) for b in balances]
    merchants = []
    for m in db.scalars(select(Merchant).order_by(Merchant.company_name)):
        product_ids = set(db.scalars(select(Product.id).where(Product.merchant_id == m.id)))
        related = [o for o in live_orders if any(i.product_id in product_ids for i in o.items)]
        merchants.append(dict(merchant=m.company_name, status=m.status.value, products=len(product_ids),
            orders=len(related), units=sum(i.quantity for o in related for i in o.items if i.product_id in product_ids),
            merchandise_value_usd=round(sum(i.quantity*i.unit_price/o.exchange_rate for o in related for i in o.items if i.product_id in product_ids), 2)))
    deliveries = []
    for o in orders:
        if not o.shipment:
            continue
        s = o.shipment
        events = sorted(s.events, key=lambda e: e.occurred_at)
        delivered_event = next((e for e in events if e.status == ShipmentStatus.DELIVERED), None)
        hours = (delivered_event.occurred_at - s.created_at).total_seconds()/3600 if delivered_event else None
        deliveries.append(dict(order_number=o.order_number, tracking_number=s.tracking_number,
            order_status=o.status.value, shipment_status="cancelled" if o.status == OrderStatus.CANCELLED else s.status.value,
            origin=s.origin_country, destination=s.destination_country,
            created_at=s.created_at.isoformat(), delivered_at=delivered_event.occurred_at.isoformat() if delivered_event else "",
            elapsed_hours=round(hours, 2) if hours is not None else None,
            had_delay=any(e.status == ShipmentStatus.DELAYED for e in events)))
    active_shipments = [d for d in deliveries if d["order_status"] != "cancelled"]
    delivered = [d for d in active_shipments if d["shipment_status"] == "delivered"]
    financial = dict(
        merchandise_value_usd=round(sum(o.subtotal/o.exchange_rate for o in live_orders), 2),
        checkout_value_usd=round(sum(o.total_amount/o.exchange_rate for o in live_orders), 2),
        captured_payments_usd=round(sum(o.total_amount/o.exchange_rate for o in live_orders if o.payment_status.value == "captured"), 2),
        shipping_charges_usd=round(sum(o.shipping_amount/o.exchange_rate for o in live_orders), 2),
        simulated_duties_usd=round(sum(o.duty_amount/o.exchange_rate for o in live_orders), 2),
        simulated_taxes_usd=round(sum(o.tax_amount/o.exchange_rate for o in live_orders), 2))
    return dict(observed_at=datetime.now(timezone.utc).isoformat(), warehouses=warehouses,
        inventory=inventory, merchants=merchants, deliveries=deliveries, financial=financial,
        shipping=dict(active_shipments=len(active_shipments), delivered=len(delivered),
            currently_delayed=sum(d["shipment_status"] == "delayed" for d in active_shipments),
            completion_percent=round(len(delivered)/len(active_shipments)*100, 2) if active_shipments else 0,
            average_delivery_hours=round(sum(d["elapsed_hours"] for d in delivered)/len(delivered), 2) if delivered else None),
        definitions={"stock": "On hand includes reserved units until delivery. Available = on hand - reserved.",
            "financial": "USD equivalents use the fixed simulated exchange rate stored at checkout. Cancelled orders are excluded. Merchandise value excludes shipping, tax and duty.",
            "delivery": "Completion is delivered / non-cancelled shipments. No promised delivery dates exist, so this is not an on-time delivery rate.",
            "warehouse": "Unit-based utilization = on hand / unit capacity. This is not physical volume utilization."})


@router.get("/analytics/detail", tags=["Executive Analytics"])
def analytics(db: Db, _: Staff):
    return report_data(db)


@router.get("/admin/audit", tags=["Administration"])
def audit_history(db: Db, _: Admin, limit: int = 100):
    return [dict(id=a.id, actor_id=a.actor_id, action=a.action, entity_type=a.entity_type,
                 entity_id=a.entity_id, details=a.details, created_at=a.created_at.isoformat())
            for a in db.scalars(select(AuditLog).order_by(AuditLog.created_at.desc()).limit(max(1, min(limit, 500))))]


def csv_response(rows, filename):
    stream = io.StringIO(newline="")
    if rows:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        for row in rows:
            # Neutralize spreadsheet formulas in untrusted names and references.
            writer.writerow({k: ("'"+v if isinstance(v, str) and v.lstrip().startswith(("=", "+", "-", "@")) else v)
                             for k, v in row.items()})
    return Response("\ufeff" + stream.getvalue(), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="{filename}.csv"', "Cache-Control": "no-store"})


@router.get("/reports/{kind}", tags=["Reports"])
def export_report(kind: Literal["inventory", "warehouses", "merchants", "deliveries", "financial", "orders", "forecast"], db: Db, _: Staff):
    if kind == "orders":
        rows = [dict(order_number=o.order_number, product=i.product.name, sku=i.product.sku,
            quantity=i.quantity, warehouse=i.warehouse.code, status=o.status.value,
            payment_status=o.payment_status.value, currency=o.currency, unit_price=i.unit_price,
            line_total=round(i.unit_price*i.quantity, 2), order_total=o.total_amount,
            exchange_rate=o.exchange_rate, destination=o.destination_country, created_at=o.created_at.isoformat())
            for o in db.scalars(select(Order).order_by(Order.created_at.desc())) for i in o.items]
    elif kind == "forecast":
        from app.models import ForecastResult
        rows = [dict(product=f.product.name, warehouse=f.warehouse.code, date=f.forecast_date.isoformat(),
            predicted_units=f.predicted_demand, lower_estimate=f.lower_bound, upper_estimate=f.upper_bound,
            mae=f.mae, rmse=f.rmse, model=f.model_name, generated_at=f.created_at.isoformat())
            for f in db.scalars(select(ForecastResult).order_by(ForecastResult.forecast_date))]
    else:
        data = report_data(db)
        rows = [data[kind]] if kind == "financial" else data[kind]
    return csv_response(rows, f"globalcommerce-{kind}")


@router.get("/forecast/evaluation", tags=["Forecasting"])
def evaluation(db: Db, _: Staff):
    result = db.scalar(select(ForecastEvaluation).order_by(ForecastEvaluation.created_at.desc()))
    return dict(id=result.id, created_at=result.created_at.isoformat(), horizon_days=result.horizon_days,
                **json.loads(result.details)) if result else {"series": [], "message": "Run forecasting to generate evaluation evidence."}


@router.get("/marketplace/my-report", tags=["Marketplace"])
def own_merchant_report(db: Db, user: Annotated[User, Depends(require_roles(Role.MERCHANT))]):
    from app.models import OrderItem
    merchant_ids = list(db.scalars(select(Merchant.id).where(Merchant.user_id == user.id)))
    lines = db.scalars(select(OrderItem).join(Product).join(Order, OrderItem.order_id == Order.id)
        .where(Product.merchant_id.in_(merchant_ids), Order.status != OrderStatus.CANCELLED)).all()
    return dict(orders=len({i.order_id for i in lines}), units=sum(i.quantity for i in lines),
        merchandise_value_usd=round(sum(i.unit_price*i.quantity/i.order.exchange_rate for i in lines), 2),
        lines=[dict(order_number=i.order.order_number, product=i.product.name, quantity=i.quantity,
                    status=i.order.status.value, line_value_usd=round(i.unit_price*i.quantity/i.order.exchange_rate, 2)) for i in lines])
