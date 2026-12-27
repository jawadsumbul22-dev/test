"""Object-level access rules shared by API handlers and commerce services."""
from fastapi import HTTPException
from sqlalchemy import select
from app.models import Customer, Merchant, Order, Role


def customer_access(db, user, customer_id):
    customer = db.get(Customer, customer_id)
    if not customer:
        raise HTTPException(404, "Customer not found")
    if user.role == Role.CUSTOMER and customer.user_id != user.id:
        raise HTTPException(403, "You can only use your own customer account")
    if user.role == Role.MERCHANT:
        raise HTTPException(403, "Merchant accounts cannot place customer orders")
    return customer


def order_access(db, user, order):
    if user.role == Role.CUSTOMER:
        customer_access(db, user, order.customer_id)
    if user.role == Role.MERCHANT:
        merchant_ids = set(db.scalars(select(Merchant.id).where(Merchant.user_id == user.id)))
        if any(item.product.merchant_id not in merchant_ids for item in order.items):
            raise HTTPException(403, "Order belongs to another merchant")
    return order


def product_access(db, user, product):
    if user.role == Role.MERCHANT and product.merchant.user_id != user.id:
        raise HTTPException(403, "Product belongs to another merchant")
    return product
