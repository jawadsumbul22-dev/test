import json
import secrets
from decimal import Decimal, ROUND_HALF_UP
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload
from fastapi import HTTPException

from app.models import (
    AuditLog, InventoryBalance, MovementType, Order, OrderItem, OrderStatus,
    Payment, PaymentStatus, Product, Shipment, ShipmentStatus, StockMovement,
    TrackingEvent, User, Customer, MerchantStatus, Role,
)
from app.schemas import OrderCreate
from app.access import customer_access


EXCHANGE_RATES = {"USD": 1.0, "GBP": 0.78, "AED": 3.67, "PKR": 280.0, "EUR": 0.92}


def create_order(db: Session, payload: OrderCreate, actor: User) -> Order:
    customer = customer_access(db, actor, payload.customer_id)
    db.scalar(select(Customer).where(Customer.id == customer.id).with_for_update())
    if not customer.is_active:
        raise HTTPException(409, "Customer account is inactive")
    existing = db.scalar(select(Order).where(Order.idempotency_key == payload.idempotency_key))
    if existing:
        expected = sorted((i.product_id, i.quantity) for i in payload.items)
        actual = sorted((i.product_id, i.quantity) for i in existing.items)
        if (existing.customer_id != payload.customer_id or expected != actual
                or existing.currency != payload.currency.upper()
                or existing.destination_country != payload.destination_country.upper()):
            raise HTTPException(409, "Idempotency key already used for a different order")
        return get_order(db, existing.id)

    currency = payload.currency.upper()
    if currency not in EXCHANGE_RATES:
        raise HTTPException(status_code=400, detail=f"Unsupported simulated currency: {currency}")

    order = Order(
        order_number=f"GC-{secrets.token_hex(4).upper()}",
        customer_id=payload.customer_id,
        destination_country=payload.destination_country.upper(),
        currency=currency,
        exchange_rate=EXCHANGE_RATES[currency],
        subtotal=0,
        shipping_amount=0,
        duty_amount=0,
        tax_amount=0,
        total_amount=0,
        status=OrderStatus.PENDING,
        payment_status=PaymentStatus.PENDING,
        idempotency_key=payload.idempotency_key,
    )
    db.add(order)
    db.flush()

    subtotal_local = Decimal("0")
    total_weight = 0.0
    origin_countries: list[str] = []
    requested_items = sorted(payload.items, key=lambda item: item.product_id)
    product_ids = [item.product_id for item in requested_items]
    balances = list(db.scalars(select(InventoryBalance).where(InventoryBalance.product_id.in_(product_ids))
        .order_by(InventoryBalance.product_id, InventoryBalance.warehouse_id).with_for_update()))
    by_warehouse = {}
    for balance in balances:
        by_warehouse.setdefault(balance.warehouse_id, {})[balance.product_id] = balance
    candidates = [rows for rows in by_warehouse.values()
                  if all(item.product_id in rows and rows[item.product_id].available >= item.quantity for item in requested_items)]
    if not candidates:
        raise HTTPException(409, "Insufficient available inventory in a single warehouse for this order")
    allocation = max(candidates, key=lambda rows: sum(rows[i.product_id].available for i in requested_items))
    for requested in requested_items:
        product = db.get(Product, requested.product_id)
        if not product or not product.active:
            raise HTTPException(status_code=404, detail=f"Product {requested.product_id} not found")
        if product.merchant.status != MerchantStatus.VERIFIED:
            raise HTTPException(409, "Product merchant is not verified")
        balance = allocation[product.id]
        if not balance or balance.available < requested.quantity:
            raise HTTPException(status_code=409, detail=f"Insufficient available inventory for {product.sku}")

        balance.reserved += requested.quantity
        db.add(StockMovement(
            inventory_id=balance.id,
            movement_type=MovementType.RESERVATION,
            quantity=requested.quantity,
            reference=order.order_number,
        ))
        unit_price = (Decimal(str(product.unit_price_usd)) * Decimal(str(EXCHANGE_RATES[currency]))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        db.add(OrderItem(
            order_id=order.id,
            product_id=product.id,
            warehouse_id=balance.warehouse_id,
            quantity=requested.quantity,
            unit_price=float(unit_price),
        ))
        subtotal_local += unit_price * requested.quantity
        total_weight += product.weight_kg * requested.quantity
        origin_countries.append(balance.warehouse.country_code)

    rate = EXCHANGE_RATES[currency]
    shipping_usd = 12.0 + 3.2 * total_weight
    order.subtotal = float(subtotal_local)
    order.shipping_amount = round(shipping_usd * rate, 2)
    order.duty_amount = float((subtotal_local * Decimal("0.05")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
    order.tax_amount = round((order.subtotal + order.duty_amount) * 0.08, 2)
    order.total_amount = round(order.subtotal + order.shipping_amount + order.duty_amount + order.tax_amount, 2)
    order.status = OrderStatus.CONFIRMED
    order.payment_status = PaymentStatus.AUTHORIZED

    payment = Payment(
        order_id=order.id,
        transaction_reference=f"SIM-{secrets.token_hex(5).upper()}",
        amount=order.total_amount,
        currency=currency,
        status=PaymentStatus.AUTHORIZED,
    )
    origin = origin_countries[0] if origin_countries else "AE"
    shipment = Shipment(
        order_id=order.id,
        tracking_number=f"GCL{secrets.token_hex(6).upper()}",
        origin_country=origin,
        destination_country=order.destination_country,
        status=ShipmentStatus.CREATED,
    )
    db.add_all([payment, shipment])
    db.flush()
    db.add(TrackingEvent(
        shipment_id=shipment.id,
        status=ShipmentStatus.CREATED,
        location=f"{origin} fulfilment centre",
        note="Shipment created after payment authorization and inventory reservation.",
    ))
    db.add(AuditLog(
        actor_id=actor.id,
        action="order.create",
        entity_type="order",
        entity_id=order.id,
        details=json.dumps({"order_number": order.order_number, "currency": currency}),
    ))
    db.commit()
    return get_order(db, order.id)


def get_order(db: Session, order_id: str) -> Order:
    order = db.scalar(
        select(Order)
        .where(Order.id == order_id)
        .options(selectinload(Order.items), selectinload(Order.payment), selectinload(Order.shipment).selectinload(Shipment.events))
    )
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    return order


def cancel_order(db: Session, order_id: str, actor: User) -> Order:
    order = db.scalar(
        select(Order)
        .where(Order.id == order_id)
        .with_for_update().execution_options(populate_existing=True)
        .options(selectinload(Order.items), selectinload(Order.payment), selectinload(Order.shipment))
    )
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    if order.status == OrderStatus.CANCELLED:
        raise HTTPException(status_code=409, detail="Order is already cancelled")
    if order.status == OrderStatus.DELIVERED or (order.shipment and order.shipment.status in {
        ShipmentStatus.IN_TRANSIT, ShipmentStatus.CUSTOMS, ShipmentStatus.OUT_FOR_DELIVERY,
        ShipmentStatus.DELIVERED, ShipmentStatus.DELAYED,
    }):
        raise HTTPException(status_code=409, detail="Order cannot be cancelled after dispatch")

    for item in order.items:
        balance = db.scalar(
            select(InventoryBalance)
            .where(
                InventoryBalance.product_id == item.product_id,
                InventoryBalance.warehouse_id == item.warehouse_id,
            )
            .with_for_update()
        )
        if not balance or balance.reserved < item.quantity:
            raise HTTPException(409, "Stock reservation mismatch; review the stock ledger")
        if balance:
            balance.reserved -= item.quantity
            db.add(StockMovement(
                inventory_id=balance.id,
                movement_type=MovementType.RELEASE,
                quantity=item.quantity,
                reference=order.order_number,
            ))

    order.status = OrderStatus.CANCELLED
    order.payment_status = PaymentStatus.REFUNDED
    if order.payment:
        order.payment.status = PaymentStatus.REFUNDED
    db.add(AuditLog(
        actor_id=actor.id,
        action="order.cancel",
        entity_type="order",
        entity_id=order.id,
        details=json.dumps({"order_number": order.order_number, "released_items": len(order.items)}),
    ))
    db.commit()
    return get_order(db, order.id)


def advance_shipment(db: Session, shipment_id: str, status: ShipmentStatus, location: str, note: str, actor: User) -> Shipment:
    order_id = db.scalar(select(Shipment.order_id).where(Shipment.id == shipment_id))
    if not order_id:
        raise HTTPException(404, "Shipment not found")
    # Cancellation and shipment advancement lock the same order first.
    db.scalar(select(Order).where(Order.id == order_id).with_for_update().execution_options(populate_existing=True))
    shipment = db.scalar(select(Shipment).where(Shipment.id == shipment_id).options(selectinload(Shipment.events), selectinload(Shipment.order).selectinload(Order.items)))
    if not shipment:
        raise HTTPException(status_code=404, detail="Shipment not found")

    if shipment.order.status == OrderStatus.CANCELLED:
        raise HTTPException(status_code=409, detail="A cancelled order cannot be shipped")
    transitions = {
        ShipmentStatus.CREATED: {ShipmentStatus.PICKED},
        ShipmentStatus.PICKED: {ShipmentStatus.IN_TRANSIT},
        ShipmentStatus.IN_TRANSIT: {ShipmentStatus.CUSTOMS, ShipmentStatus.DELAYED},
        ShipmentStatus.CUSTOMS: {ShipmentStatus.OUT_FOR_DELIVERY, ShipmentStatus.DELAYED},
        ShipmentStatus.OUT_FOR_DELIVERY: {ShipmentStatus.DELIVERED, ShipmentStatus.DELAYED},
        ShipmentStatus.DELAYED: {ShipmentStatus.IN_TRANSIT, ShipmentStatus.CUSTOMS, ShipmentStatus.OUT_FOR_DELIVERY},
        ShipmentStatus.DELIVERED: set(),
    }
    if status not in transitions[shipment.status]:
        raise HTTPException(
            status_code=409,
            detail=f"Invalid shipment transition: {shipment.status.value} to {status.value}",
        )

    shipment.status = status
    if status in {ShipmentStatus.PICKED, ShipmentStatus.IN_TRANSIT, ShipmentStatus.CUSTOMS, ShipmentStatus.OUT_FOR_DELIVERY}:
        shipment.order.status = OrderStatus.SHIPPED if status != ShipmentStatus.PICKED else OrderStatus.FULFILLING
    elif status == ShipmentStatus.DELIVERED:
        shipment.order.status = OrderStatus.DELIVERED
        shipment.order.payment_status = PaymentStatus.CAPTURED
        if shipment.order.payment:
            shipment.order.payment.status = PaymentStatus.CAPTURED
        for item in shipment.order.items:
            balance = db.scalar(select(InventoryBalance).where(InventoryBalance.product_id == item.product_id, InventoryBalance.warehouse_id == item.warehouse_id).with_for_update())
            if not balance or balance.reserved < item.quantity or balance.on_hand < item.quantity:
                raise HTTPException(409, "Stock reservation mismatch; review the stock ledger")
            if balance:
                balance.on_hand -= item.quantity
                balance.reserved -= item.quantity
                db.add(StockMovement(inventory_id=balance.id, movement_type=MovementType.SHIPMENT, quantity=item.quantity, reference=shipment.order.order_number))

    db.add(TrackingEvent(shipment_id=shipment.id, status=status, location=location, note=note))
    db.add(AuditLog(actor_id=actor.id, action="shipment.advance", entity_type="shipment", entity_id=shipment.id, details=json.dumps({"status": status.value, "location": location})))
    db.commit()
    db.refresh(shipment)
    return db.scalar(select(Shipment).where(Shipment.id == shipment.id).options(selectinload(Shipment.events)))
