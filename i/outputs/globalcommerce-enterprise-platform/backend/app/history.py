import csv
import io
from datetime import date
from typing import Annotated
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy import delete, select
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import AuditLog, ForecastResult, Product, ReplenishmentRecommendation, Role, SalesHistory, User, Warehouse
from app.security import require_roles
from app.services.forecasting import forecast_lock
from app.administration import csv_response

router = APIRouter(prefix="/api/v1/forecast", tags=["Forecasting"])
Db = Annotated[Session, Depends(get_db)]
Analyst = Annotated[User, Depends(require_roles(Role.ADMIN, Role.ANALYST))]


@router.get("/history.csv")
def export_history(db: Db, _: Analyst):
    rows = [dict(sku=h.product.sku, warehouse_code=h.warehouse.code,
        sale_date=h.sale_date.isoformat(), quantity=h.quantity)
        for h in db.scalars(select(SalesHistory).order_by(SalesHistory.sale_date))]
    return csv_response(rows, "globalcommerce-sales-history")


@router.post("/import")
async def import_history(db: Db, actor: Analyst, file: UploadFile = File(...)):
    raw = await file.read(2_000_001)
    await file.close()
    if len(raw) > 2_000_000:
        raise HTTPException(413, "CSV exceeds the 2 MB limit")
    try:
        reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
        if reader.fieldnames != ["sku", "warehouse_code", "sale_date", "quantity"]:
            raise ValueError("Required header: sku,warehouse_code,sale_date,quantity")
        products = {p.sku: p.id for p in db.scalars(select(Product))}
        warehouses = {w.code: w.id for w in db.scalars(select(Warehouse))}
        parsed, keys = [], set()
        for line, row in enumerate(reader, 2):
            if line > 20001:
                raise ValueError("Maximum 20,000 rows")
            if None in row or any(v is None for v in row.values()):
                raise ValueError(f"Row {line}: expected exactly four columns")
            sku, warehouse = row["sku"].strip().upper(), row["warehouse_code"].strip().upper()
            if sku not in products or warehouse not in warehouses:
                raise ValueError(f"Row {line}: unknown SKU or warehouse code")
            day = date.fromisoformat(row["sale_date"].strip())
            qty = int(row["quantity"])
            if day > date.today() or day.year < 2000 or not 0 <= qty <= 100000:
                raise ValueError(f"Row {line}: invalid date or quantity (0-100000)")
            key = (products[sku], warehouses[warehouse], day)
            if key in keys:
                raise ValueError(f"Row {line}: duplicate product/warehouse/date")
            keys.add(key)
            parsed.append((*key, qty))
        if not parsed:
            raise ValueError("CSV contains no data")
    except (UnicodeError, ValueError, csv.Error) as exc:
        raise HTTPException(422, str(exc)) from exc
    forecast_lock(db)
    for product_id, warehouse_id, day, qty in parsed:
        db.execute(delete(SalesHistory).where(SalesHistory.product_id == product_id,
            SalesHistory.warehouse_id == warehouse_id, SalesHistory.sale_date == day))
        db.add(SalesHistory(product_id=product_id, warehouse_id=warehouse_id, sale_date=day, quantity=qty))
    db.execute(delete(ForecastResult))
    db.execute(delete(ReplenishmentRecommendation))
    db.add(AuditLog(actor_id=actor.id, action="history.import", entity_type="sales_history",
        entity_id=actor.id, details=f"Upserted {len(parsed)} daily observations. Previous forecast invalidated."))
    db.commit()
    return {"imported_rows": len(parsed), "series": len({(p, w) for p, w, _, _ in parsed}),
        "message": "Daily observations saved. Previous forecasts cleared; run forecasting again."}
