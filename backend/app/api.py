from datetime import datetime, timedelta, timezone
import asyncio
import math
from typing import Annotated

import httpx
from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.database import get_db
from app.models import (
    AuditLog, Customer, ForecastResult, InventoryBalance, Merchant, MerchantStatus,
    MovementType, Order, OrderItem, OrderStatus, Product, ReplenishmentRecommendation, Role,
    Shipment, ShipmentStatus, StockMovement, User, Warehouse,
)
from app.schemas import (
    CustomerOut, DashboardSummary, ForecastOut, ForecastRun, InventoryOut,
    InventoryReceive, MerchantCreate, MerchantOut, MerchantUpdate, OrderCreate,
    OrderOut, ProductCreate, ProductOut, RecommendationOut, ShipmentAdvance,
    MonitoringSummary, ShipmentOut, StockMovementOut, Token, UserOut, WarehouseOut,
)
from app.config import get_settings
from app.security import authenticate_user, create_access_token, get_current_user, require_roles
from app.services.forecasting import run_forecasts
from app.services.orders import advance_shipment, cancel_order, create_order, get_order
from app.access import customer_access, order_access, product_access
from app.administration import new_account, validate_product


router = APIRouter(prefix="/api/v1")
settings = get_settings()
Db = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(get_current_user)]
AdminUser = Annotated[User, Depends(require_roles(Role.ADMIN))]
OperationsUser = Annotated[User, Depends(require_roles(Role.ADMIN, Role.WAREHOUSE))]
CatalogUser = Annotated[User, Depends(require_roles(Role.ADMIN, Role.MERCHANT))]
StaffUser = Annotated[User, Depends(require_roles(Role.ADMIN, Role.WAREHOUSE, Role.LOGISTICS, Role.ANALYST))]
LogisticsUser = Annotated[User, Depends(require_roles(Role.ADMIN, Role.LOGISTICS, Role.WAREHOUSE))]
AnalystUser = Annotated[User, Depends(require_roles(Role.ADMIN, Role.ANALYST))]


@router.post("/auth/token", response_model=Token, tags=["Authentication"])
def login(form: Annotated[OAuth2PasswordRequestForm, Depends()], db: Db) -> Token:
    user = authenticate_user(db, form.username, form.password)
    if not user:
        raise HTTPException(status_code=401, detail="Incorrect email or password", headers={"WWW-Authenticate": "Bearer"})
    return Token(access_token=create_access_token(user.id, user.role))


@router.get("/auth/me", response_model=UserOut, tags=["Authentication"])
def current_user(user: CurrentUser) -> User:
    return user


@router.get("/marketplace/merchants", response_model=list[MerchantOut], tags=["Marketplace"])
def list_merchants(db: Db, user: CurrentUser) -> list[Merchant]:
    query = select(Merchant).order_by(Merchant.created_at.desc())
    if user.role == Role.MERCHANT:
        query = query.where(Merchant.user_id == user.id)
    if user.role == Role.CUSTOMER:
        query = query.where(Merchant.status == MerchantStatus.VERIFIED)
    return list(db.scalars(query).all())


@router.post("/marketplace/merchants", response_model=MerchantOut, status_code=201, tags=["Marketplace"])
def register_merchant(payload: MerchantCreate, db: Db, user: AdminUser) -> Merchant:
    if not payload.country_code.isascii() or not payload.country_code.isalpha():
        raise HTTPException(422, "Use a two-letter country code")
    if db.scalar(select(Merchant.id).where(func.lower(Merchant.company_name) == payload.company_name.strip().lower())):
        raise HTTPException(409, "Company already registered")
    if bool(payload.email) != bool(payload.password):
        raise HTTPException(422, "Provide both email and password for a merchant login")
    merchant = Merchant(company_name=payload.company_name, country_code=payload.country_code.upper())
    if payload.email:
        account = new_account(db, payload.email, payload.password, payload.company_name, Role.MERCHANT)
        merchant.user_id = account.id
    db.add(merchant)
    db.flush()
    db.add(AuditLog(actor_id=user.id, action="merchant.register", entity_type="merchant", entity_id=merchant.id, details=merchant.company_name))
    db.commit()
    db.refresh(merchant)
    return merchant


@router.patch("/marketplace/merchants/{merchant_id}", response_model=MerchantOut, tags=["Marketplace"])
def review_merchant(merchant_id: str, payload: MerchantUpdate, db: Db, user: AdminUser) -> Merchant:
    merchant = db.get(Merchant, merchant_id)
    if not merchant:
        raise HTTPException(status_code=404, detail="Merchant not found")
    merchant.status = payload.status
    merchant.verification_notes = payload.verification_notes
    db.add(AuditLog(actor_id=user.id, action="merchant.review", entity_type="merchant", entity_id=merchant.id, details=payload.status.value))
    db.commit()
    db.refresh(merchant)
    return merchant


@router.get("/customers", response_model=list[CustomerOut], tags=["Marketplace"])
def list_customers(db: Db, user: CurrentUser) -> list[Customer]:
    query = select(Customer).order_by(Customer.display_name)
    if user.role == Role.CUSTOMER:
        query = query.where(Customer.user_id == user.id)
    elif user.role == Role.MERCHANT:
        return []
    return list(db.scalars(query).all())


@router.get("/catalog/products", response_model=list[ProductOut], tags=["Catalogue"])
def list_products(db: Db, user: CurrentUser) -> list[Product]:
    query = select(Product).order_by(Product.name)
    if user.role == Role.MERCHANT:
        query = query.join(Merchant).where(Merchant.user_id == user.id)
    elif user.role == Role.CUSTOMER:
        query = query.join(Merchant).where(Product.active.is_(True), Merchant.status == MerchantStatus.VERIFIED)
    return list(db.scalars(query).all())


@router.post("/catalog/products", response_model=ProductOut, status_code=201, tags=["Catalogue"])
def create_product(payload: ProductCreate, db: Db, user: CatalogUser) -> Product:
    validate_product(db, payload, user)
    if db.scalar(select(Product).where(Product.sku == payload.sku.upper())):
        raise HTTPException(status_code=409, detail="SKU already exists")
    product_data = payload.model_dump()
    product_data["sku"] = payload.sku.upper()
    product = Product(**product_data)
    db.add(product)
    db.flush()
    db.add(AuditLog(actor_id=user.id, action="product.create", entity_type="product", entity_id=product.id, details=product.sku))
    db.commit()
    db.refresh(product)
    return product


@router.get("/inventory/warehouses", response_model=list[WarehouseOut], tags=["Inventory"])
def list_warehouses(db: Db, _: CurrentUser) -> list[Warehouse]:
    return list(db.scalars(select(Warehouse).order_by(Warehouse.code)).all())


@router.get("/inventory/balances", response_model=list[InventoryOut], tags=["Inventory"])
def list_inventory(db: Db, _: StaffUser) -> list[InventoryBalance]:
    return list(db.scalars(select(InventoryBalance).order_by(InventoryBalance.warehouse_id, InventoryBalance.product_id)).all())


@router.post("/inventory/receive", response_model=InventoryOut, tags=["Inventory"])
def receive_inventory(payload: InventoryReceive, db: Db, user: OperationsUser) -> InventoryBalance:
    if not db.get(Product, payload.product_id):
        raise HTTPException(404, "Product not found")
    warehouse = db.scalar(select(Warehouse).where(Warehouse.id == payload.warehouse_id).with_for_update())
    if not warehouse:
        raise HTTPException(404, "Warehouse not found")
    balance = db.scalar(select(InventoryBalance).where(InventoryBalance.product_id == payload.product_id, InventoryBalance.warehouse_id == payload.warehouse_id).with_for_update())
    if not balance:
        balance = InventoryBalance(product_id=payload.product_id, warehouse_id=payload.warehouse_id, on_hand=0, reserved=0, reorder_point=20)
        db.add(balance)
        db.flush()
    existing = db.scalar(select(StockMovement).where(StockMovement.inventory_id == balance.id,
        StockMovement.movement_type == MovementType.RECEIPT, StockMovement.reference == payload.reference))
    if existing:
        if existing.quantity != payload.quantity:
            raise HTTPException(409, "Receipt reference already used with a different quantity")
        return balance
    total = db.scalar(select(func.sum(InventoryBalance.on_hand)).where(InventoryBalance.warehouse_id == warehouse.id)) or 0
    if total + payload.quantity > warehouse.capacity_units:
        raise HTTPException(409, "Receipt exceeds warehouse capacity")
    balance.on_hand += payload.quantity
    db.add(StockMovement(inventory_id=balance.id, movement_type=MovementType.RECEIPT, quantity=payload.quantity, reference=payload.reference))
    db.add(AuditLog(actor_id=user.id, action="inventory.receive", entity_type="inventory", entity_id=balance.id, details=f"{payload.quantity} units"))
    db.commit()
    db.refresh(balance)
    return balance


@router.get("/inventory/movements", response_model=list[StockMovementOut], tags=["Inventory"])
def list_inventory_movements(db: Db, _: StaffUser, limit: int = 100) -> list[StockMovement]:
    safe_limit = max(1, min(limit, 200))
    return list(db.scalars(select(StockMovement).order_by(StockMovement.created_at.desc()).limit(safe_limit)).all())


@router.get("/orders", response_model=list[OrderOut], tags=["Orders"])
def list_orders(db: Db, user: CurrentUser) -> list[Order]:
    statement = select(Order).options(selectinload(Order.items), selectinload(Order.payment), selectinload(Order.shipment).selectinload(Shipment.events)).order_by(Order.created_at.desc())
    if user.role == Role.CUSTOMER:
        statement = statement.join(Customer).where(Customer.user_id == user.id)
    elif user.role == Role.MERCHANT:
        # Merchant sales are exposed through a line-level report, not other parties' customer/payment records.
        return []
    return list(db.scalars(statement).all())


@router.post("/orders", response_model=OrderOut, status_code=201, tags=["Orders"])
def place_order(payload: OrderCreate, db: Db, user: CurrentUser) -> Order:
    if user.role not in {Role.ADMIN, Role.CUSTOMER}:
        raise HTTPException(403, "Only administrators and customers can place orders")
    try:
        return create_order(db, payload, user)
    except Exception:
        db.rollback()
        raise


@router.get("/orders/{order_id}", response_model=OrderOut, tags=["Orders"])
def order_detail(order_id: str, db: Db, user: CurrentUser) -> Order:
    if user.role == Role.MERCHANT:
        raise HTTPException(403, "Use the merchant sales report")
    return order_access(db, user, get_order(db, order_id))


@router.post("/orders/{order_id}/cancel", response_model=OrderOut, tags=["Orders"])
def cancel_existing_order(order_id: str, db: Db, user: OperationsUser) -> Order:
    return cancel_order(db, order_id, user)


@router.post("/shipments/{shipment_id}/advance", response_model=ShipmentOut, tags=["Logistics"])
def update_shipment(shipment_id: str, payload: ShipmentAdvance, db: Db, user: LogisticsUser) -> Shipment:
    return advance_shipment(db, shipment_id, payload.status, payload.location, payload.note, user)


@router.post("/forecast/run", response_model=list[RecommendationOut], tags=["Forecasting"])
def execute_forecast(payload: ForecastRun, db: Db, _: AnalystUser) -> list[ReplenishmentRecommendation]:
    _, recommendations = run_forecasts(db, payload.horizon_days)
    return recommendations


@router.get("/forecast/results", response_model=list[ForecastOut], tags=["Forecasting"])
def forecast_results(db: Db, _: StaffUser) -> list[ForecastResult]:
    return list(db.scalars(select(ForecastResult).order_by(ForecastResult.forecast_date, ForecastResult.product_id)).all())


@router.get("/forecast/recommendations", response_model=list[RecommendationOut], tags=["Forecasting"])
def forecast_recommendations(db: Db, _: StaffUser) -> list[ReplenishmentRecommendation]:
    return list(db.scalars(select(ReplenishmentRecommendation).order_by(ReplenishmentRecommendation.recommended_quantity.desc())).all())


@router.get("/dashboard/summary", response_model=DashboardSummary, tags=["Executive Analytics"])
def dashboard_summary(db: Db, _: StaffUser) -> DashboardSummary:
    active_merchants = db.scalar(select(func.count(Merchant.id)).where(Merchant.status == MerchantStatus.VERIFIED)) or 0
    customer_count = db.scalar(select(func.count(Customer.id))) or 0
    product_count = db.scalar(select(func.count(Product.id)).where(Product.active.is_(True))) or 0
    warehouse_count = db.scalar(select(func.count(Warehouse.id))) or 0
    order_count = db.scalar(select(func.count(Order.id))) or 0
    confirmed_orders = db.scalar(select(func.count(Order.id)).where(Order.status == OrderStatus.CONFIRMED)) or 0
    fulfilling_orders = db.scalar(select(func.count(Order.id)).where(Order.status == OrderStatus.FULFILLING)) or 0
    shipped_orders = db.scalar(select(func.count(Order.id)).where(Order.status == OrderStatus.SHIPPED)) or 0
    delivered_orders = db.scalar(select(func.count(Order.id)).where(Order.status == OrderStatus.DELIVERED)) or 0
    cancelled_orders = db.scalar(select(func.count(Order.id)).where(Order.status == OrderStatus.CANCELLED)) or 0
    in_motion = confirmed_orders + fulfilling_orders + shipped_orders
    total_order_units = db.scalar(
        select(func.coalesce(func.sum(OrderItem.quantity), 0))
        .join(Order, OrderItem.order_id == Order.id)
        .where(Order.status != OrderStatus.CANCELLED)
    ) or 0
    inventory_on_hand = db.scalar(select(func.coalesce(func.sum(InventoryBalance.on_hand), 0))) or 0
    inventory_reserved = db.scalar(select(func.coalesce(func.sum(InventoryBalance.reserved), 0))) or 0
    inventory_available = inventory_on_hand - inventory_reserved
    inventory_units = inventory_available
    low_stock = db.scalar(select(func.count(InventoryBalance.id)).where((InventoryBalance.on_hand - InventoryBalance.reserved) <= InventoryBalance.reorder_point)) or 0
    # Every order stores its local-currency total and the rate used at checkout.
    # Convert back to USD before aggregation so GBP, EUR, AED and PKR are never added together.
    gmv = db.scalar(
        select(func.coalesce(func.sum(Order.total_amount / Order.exchange_rate), 0))
        .where(Order.status != OrderStatus.CANCELLED)
    ) or 0.0
    shipments = db.scalar(select(func.count(Shipment.id)).join(Order).where(Order.status != OrderStatus.CANCELLED)) or 0
    delivered = db.scalar(select(func.count(Shipment.id)).where(Shipment.status == ShipmentStatus.DELIVERED)) or 0
    delayed = db.scalar(select(func.count(Shipment.id)).where(Shipment.status == ShipmentStatus.DELAYED)) or 0
    # Legacy field name retained for compatibility; UI labels this delivery completion.
    delivery_rate = round(delivered / shipments * 100, 1) if shipments else 0.0
    recent = list(db.scalars(select(Order).options(selectinload(Order.items), selectinload(Order.payment), selectinload(Order.shipment).selectinload(Shipment.events)).order_by(Order.created_at.desc()).limit(5)).all())
    recommendations = list(db.scalars(select(ReplenishmentRecommendation).order_by(ReplenishmentRecommendation.recommended_quantity.desc()).limit(6)).all())
    return DashboardSummary(
        active_merchants=active_merchants,
        customers=customer_count,
        products=product_count,
        warehouses=warehouse_count,
        total_orders=order_count,
        orders_in_motion=in_motion,
        confirmed_orders=confirmed_orders,
        fulfilling_orders=fulfilling_orders,
        shipped_orders=shipped_orders,
        delivered_orders=delivered_orders,
        cancelled_orders=cancelled_orders,
        total_order_units=total_order_units,
        inventory_on_hand=inventory_on_hand,
        inventory_reserved=inventory_reserved,
        inventory_available=inventory_available,
        inventory_units=inventory_units,
        low_stock_skus=low_stock,
        gross_merchandise_value=round(float(gmv), 2),
        on_time_delivery_rate=delivery_rate,
        recent_orders=recent,
        recommendations=recommendations,
    )


@router.get("/monitoring/summary", response_model=MonitoringSummary, tags=["Operations"])
async def monitoring_summary(_: StaffUser) -> MonitoringSummary:
    queries = {
        "api_up": 'up{job="globalcommerce-api"}',
        "request_rate": "sum(rate(globalcommerce_http_requests_total[5m]))",
        "latency": "histogram_quantile(0.95, sum(rate(globalcommerce_http_request_duration_seconds_bucket[5m])) by (le))",
        "error_rate": '(100 * sum(rate(globalcommerce_http_requests_total{status=~"5.."}[5m])) / clamp_min(sum(rate(globalcommerce_http_requests_total[5m])), 0.001)) or vector(0)',
    }

    def safe_number(value: str | float, scale: float = 1.0) -> float:
        number = float(value) * scale
        return number if math.isfinite(number) and number >= 0 else 0.0

    async def query(client: httpx.AsyncClient, expression: str) -> float:
        response = await client.get(f"{settings.prometheus_url.rstrip('/')}/api/v1/query", params={"query": expression})
        response.raise_for_status()
        results = response.json().get("data", {}).get("result", [])
        return safe_number(results[0]["value"][1]) if results else 0.0

    async def query_range(client: httpx.AsyncClient, expression: str, scale: float = 1.0) -> list[dict]:
        end = datetime.now(timezone.utc)
        response = await client.get(
            f"{settings.prometheus_url.rstrip('/')}/api/v1/query_range",
            params={
                "query": expression,
                "start": (end - timedelta(minutes=30)).timestamp(),
                "end": end.timestamp(),
                "step": 60,
            },
        )
        response.raise_for_status()
        results = response.json().get("data", {}).get("result", [])
        values = results[0].get("values", []) if results else []
        return [
            {
                "timestamp": datetime.fromtimestamp(float(timestamp), timezone.utc),
                "value": round(safe_number(value, scale), 3),
            }
            for timestamp, value in values
        ]

    values = {key: 0.0 for key in queries}
    histories = {"request_rate": [], "latency": [], "error_rate": []}
    metrics_status = "warming_up"
    try:
        async with httpx.AsyncClient(timeout=2.5) as client:
            current = await asyncio.gather(*(query(client, expression) for expression in queries.values()))
            values = dict(zip(queries, current))
            ranges = await asyncio.gather(query_range(client, queries["request_rate"]),
                query_range(client, queries["latency"], 1000), query_range(client, queries["error_rate"]))
            histories = dict(zip(histories, ranges))
        metrics_status = "live" if values["api_up"] else "warming_up"
    except (httpx.HTTPError, KeyError, TypeError, ValueError):
        metrics_status = "unavailable"

    return MonitoringSummary(
        api_status="healthy",
        metrics_status=metrics_status,
        request_rate_per_second=round(values["request_rate"], 3),
        p95_latency_ms=round(values["latency"] * 1000, 1),
        error_rate_percent=round(values["error_rate"], 2),
        observed_at=datetime.now(timezone.utc),
        request_rate_history=histories["request_rate"],
        latency_history=histories["latency"],
        error_rate_history=histories["error_rate"],
    )
