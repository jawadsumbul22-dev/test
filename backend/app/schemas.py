from datetime import date, datetime
from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models import MerchantStatus, MovementType, OrderStatus, PaymentStatus, Role, ShipmentStatus


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserOut(ORMModel):
    id: str
    email: str
    full_name: str
    role: Role
    is_active: bool


class MerchantCreate(BaseModel):
    company_name: str = Field(min_length=2, max_length=180)
    country_code: str = Field(min_length=2, max_length=2)
    email: str | None = Field(default=None, max_length=255, pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
    password: str | None = Field(default=None, min_length=10, max_length=128)


class MerchantUpdate(BaseModel):
    status: MerchantStatus
    verification_notes: str | None = Field(default=None, max_length=1000)


class MerchantOut(ORMModel):
    id: str
    company_name: str
    country_code: str
    status: MerchantStatus
    verification_notes: str | None
    created_at: datetime


class CustomerOut(ORMModel):
    id: str
    display_name: str
    country_code: str
    preferred_currency: str
    user_id: str | None = None
    email: str | None = None
    is_active: bool = True


class CustomerCreate(BaseModel):
    display_name: str = Field(min_length=2, max_length=160)
    country_code: str = Field(pattern=r"^[A-Za-z]{2}$")
    preferred_currency: str = Field(default="USD", pattern=r"^(USD|GBP|EUR|AED|PKR)$")
    email: str = Field(max_length=255, pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
    password: str = Field(min_length=10, max_length=128)
    is_active: bool = True


class CustomerUpdate(BaseModel):
    display_name: str = Field(min_length=2, max_length=160)
    country_code: str = Field(pattern=r"^[A-Za-z]{2}$")
    preferred_currency: str = Field(pattern=r"^(USD|GBP|EUR|AED|PKR)$")
    is_active: bool = True


class AccountUpdate(BaseModel):
    full_name: str = Field(min_length=2, max_length=160)
    is_active: bool


class StaffCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=160)
    email: str = Field(max_length=255, pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
    password: str = Field(min_length=10, max_length=128)
    role: Role


class CategoryInput(BaseModel):
    name: str = Field(min_length=2, max_length=120)


class CategoryOut(ORMModel):
    id: str
    name: str


class ProductCreate(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)
    sku: str = Field(min_length=3, max_length=64)
    name: str = Field(min_length=2, max_length=180)
    merchant_id: str
    category_id: str
    unit_price_usd: float = Field(gt=0)
    weight_kg: float = Field(gt=0)
    hs_code: str = Field(min_length=4, max_length=16)
    active: bool = True


class ProductUpdate(ProductCreate):
    active: bool = True


class WarehouseInput(BaseModel):
    code: str = Field(min_length=2, max_length=24)
    name: str = Field(min_length=2, max_length=160)
    city: str = Field(min_length=2, max_length=100)
    country_code: str = Field(pattern=r"^[A-Za-z]{2}$")
    capacity_units: int = Field(gt=0, le=10000000)


class InventoryAdjust(BaseModel):
    on_hand: int = Field(ge=0, le=10000000)
    reorder_point: int = Field(ge=0, le=1000000)
    reason: str = Field(min_length=5, max_length=100)


class ProductOut(ORMModel):
    id: str
    sku: str
    name: str
    merchant_id: str
    category_id: str
    unit_price_usd: float
    weight_kg: float
    hs_code: str
    active: bool


class WarehouseOut(ORMModel):
    id: str
    code: str
    name: str
    city: str
    country_code: str
    capacity_units: int


class InventoryReceive(BaseModel):
    product_id: str
    warehouse_id: str
    quantity: int = Field(gt=0, le=100000)
    reference: str = Field(min_length=2, max_length=100)


class InventoryOut(ORMModel):
    id: str
    product_id: str
    warehouse_id: str
    on_hand: int
    reserved: int
    reorder_point: int
    available: int


class StockMovementOut(ORMModel):
    id: str
    inventory_id: str
    movement_type: MovementType
    quantity: int
    reference: str
    created_at: datetime


class OrderItemCreate(BaseModel):
    product_id: str
    quantity: int = Field(gt=0, le=100)


class OrderCreate(BaseModel):
    customer_id: str
    destination_country: str = Field(min_length=2, max_length=2)
    currency: str = Field(default="USD", min_length=3, max_length=3)
    idempotency_key: str = Field(min_length=8, max_length=80)
    items: list[OrderItemCreate] = Field(min_length=1, max_length=20)

    @field_validator("items")
    @classmethod
    def unique_products(cls, items):
        if len({item.product_id for item in items}) != len(items):
            raise ValueError("Each product must appear once; combine its quantity")
        return items

    @field_validator("destination_country")
    @classmethod
    def country_letters(cls, value):
        if not value.isascii() or not value.isalpha():
            raise ValueError("Use a two-letter country code")
        return value.upper()


class OrderItemOut(ORMModel):
    product_id: str
    warehouse_id: str
    quantity: int
    unit_price: float


class TrackingEventOut(ORMModel):
    status: ShipmentStatus
    location: str
    note: str
    occurred_at: datetime


class ShipmentOut(ORMModel):
    id: str
    tracking_number: str
    carrier: str
    origin_country: str
    destination_country: str
    status: ShipmentStatus
    events: list[TrackingEventOut] = []


class PaymentOut(ORMModel):
    provider: str
    transaction_reference: str
    amount: float
    currency: str
    status: PaymentStatus
    created_at: datetime


class OrderOut(ORMModel):
    id: str
    order_number: str
    customer_id: str
    destination_country: str
    currency: str
    exchange_rate: float
    subtotal: float
    shipping_amount: float
    duty_amount: float
    tax_amount: float
    total_amount: float
    status: OrderStatus
    payment_status: PaymentStatus
    created_at: datetime
    items: list[OrderItemOut] = []
    payment: PaymentOut | None = None
    shipment: ShipmentOut | None = None


class ShipmentAdvance(BaseModel):
    status: ShipmentStatus
    location: str = Field(min_length=2, max_length=160)
    note: str = Field(min_length=2, max_length=255)


class ForecastRun(BaseModel):
    horizon_days: int = Field(default=7, ge=1, le=30)


class ForecastOut(ORMModel):
    id: str
    product_id: str
    warehouse_id: str
    forecast_date: date
    predicted_demand: float
    lower_bound: float
    upper_bound: float
    model_name: str
    mae: float
    rmse: float
    created_at: datetime


class RecommendationOut(ORMModel):
    id: str
    product_id: str
    warehouse_id: str
    forecast_horizon_days: int
    predicted_demand: float
    available_stock: int
    recommended_quantity: int
    risk_level: str
    rationale: str
    created_at: datetime


class DashboardSummary(BaseModel):
    active_merchants: int
    customers: int
    products: int
    warehouses: int
    total_orders: int
    orders_in_motion: int
    confirmed_orders: int
    fulfilling_orders: int
    shipped_orders: int
    delivered_orders: int
    cancelled_orders: int
    total_order_units: int
    inventory_on_hand: int
    inventory_reserved: int
    inventory_available: int
    inventory_units: int
    low_stock_skus: int
    gross_merchandise_value: float
    on_time_delivery_rate: float
    recent_orders: list[OrderOut]
    recommendations: list[RecommendationOut]


class MetricPoint(BaseModel):
    timestamp: datetime
    value: float


class MonitoringSummary(BaseModel):
    api_status: str
    metrics_status: str
    request_rate_per_second: float
    p95_latency_ms: float
    error_rate_percent: float
    observed_at: datetime
    request_rate_history: list[MetricPoint] = Field(default_factory=list)
    latency_history: list[MetricPoint] = Field(default_factory=list)
    error_rate_history: list[MetricPoint] = Field(default_factory=list)
