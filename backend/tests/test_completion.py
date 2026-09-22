import csv
import io
from datetime import date
import pytest
from fastapi.testclient import TestClient
from app.main import app

BASE = "/api/v1"


def login(c, email="admin@globalcommerce.local", password="Admin123!"):
    r = c.post(BASE+"/auth/token", data={"username": email, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer "+r.json()["access_token"]}


def payload(c, h, key="completion-order"):
    return dict(customer_id=c.get(BASE+"/customers", headers=h).json()[0]["id"],
        destination_country="GB", currency="GBP", idempotency_key=key,
        items=[dict(product_id=c.get(BASE+"/catalog/products", headers=h).json()[0]["id"], quantity=2)])


def test_registration_status_catalogue_and_audit():
    with TestClient(app) as c:
        h = login(c)
        customer = dict(display_name="Exam Buyer", country_code="DE", preferred_currency="EUR",
                        email="exam@example.test", password="SecureDemo123!")
        r = c.post(BASE+"/customers", headers=h, json=customer)
        assert r.status_code == 201, r.text
        assert c.post(BASE+"/customers", headers=h, json=customer).status_code == 409
        own = login(c, customer["email"], customer["password"])
        assert len(c.get(BASE+"/customers", headers=own).json()) == 1
        assert c.get(BASE+"/admin/accounts", headers=own).status_code == 403
        updated = {k: customer[k] for k in ["display_name", "country_code", "preferred_currency"]}
        updated["is_active"] = False
        assert c.patch(BASE+"/customers/"+r.json()["id"], headers=h, json=updated).status_code == 200
        assert c.get(BASE+"/auth/me", headers=own).status_code == 401
        merchant = c.post(BASE+"/marketplace/merchants", headers=h, json=dict(company_name="Exam Store", country_code="AE", email="seller@example.test", password="SecureDemo123!"))
        assert merchant.status_code == 201, merchant.text
        assert c.patch(BASE+"/marketplace/merchants/"+merchant.json()["id"], headers=h, json={"status": "verified", "verification_notes": "Simulated review complete"}).status_code == 200
        cat = c.post(BASE+"/catalog/categories", headers=h, json={"name": "Accessories"})
        assert cat.status_code == 201
        assert c.post(BASE+"/catalog/categories", headers=h, json={"name": "accessories"}).status_code == 409
        product = dict(sku="EXAM-01", name="Exam Product", merchant_id=merchant.json()["id"], category_id=cat.json()["id"], unit_price_usd=19.99, weight_kg=0.5, hs_code="1234.56")
        created = c.post(BASE+"/catalog/products", headers=h, json=product)
        assert created.status_code == 201, created.text
        assert c.patch(BASE+"/catalog/products/"+created.json()["id"], headers=h, json={**product, "active": False}).json()["active"] is False
        audit = c.get(BASE+"/admin/audit", headers=h).json()
        assert {"customer.register", "merchant.review", "product.update"}.issubset({a["action"] for a in audit})


def test_customer_object_authorization():
    with TestClient(app) as c:
        admin, customer = login(c), login(c, "customer@globalcommerce.local", "Customer123!")
        other = c.post(BASE+"/customers", headers=admin, json=dict(display_name="Other Buyer", country_code="GB", preferred_currency="GBP", email="other@example.test", password="OtherPassword123!" )).json()
        p = payload(c, admin)
        p["customer_id"] = other["id"]
        assert c.post(BASE+"/orders", headers=customer, json=p).status_code == 403
        o = c.post(BASE+"/orders", headers=admin, json=p).json()
        assert c.get(BASE+"/orders/"+o["id"], headers=customer).status_code == 403
        assert c.get(BASE+"/orders", headers=customer).json() == []
        assert c.post(BASE+"/forecast/run", headers=customer, json={"horizon_days": 7}).status_code == 403
        assert c.get(BASE+"/analytics/detail", headers=customer).status_code == 403


def test_idempotency_payload_conflict_and_landed_cost_reconciliation():
    with TestClient(app) as c:
        h = login(c)
        p = payload(c, h)
        o = c.post(BASE+"/orders", headers=h, json=p).json()
        assert o["subtotal"] == pytest.approx(sum(i["quantity"]*i["unit_price"] for i in o["items"]), abs=.001)
        assert o["total_amount"] == pytest.approx(sum(o[k] for k in ["subtotal", "shipping_amount", "duty_amount", "tax_amount"]), abs=.001)
        p["items"][0]["quantity"] += 1
        assert c.post(BASE+"/orders", headers=h, json=p).status_code == 409
        p["idempotency_key"] = "duplicate-line-test"
        p["items"] *= 2
        assert c.post(BASE+"/orders", headers=h, json=p).status_code == 422


def test_receipts_are_idempotent_capacity_is_enforced_and_adjustment_protects_reservations():
    with TestClient(app) as c:
        h = login(c)
        balance = c.get(BASE+"/inventory/balances", headers=h).json()[0]
        receipt = dict(product_id=balance["product_id"], warehouse_id=balance["warehouse_id"], quantity=5, reference="UNIQUE-RECEIPT-01")
        first = c.post(BASE+"/inventory/receive", headers=h, json=receipt)
        second = c.post(BASE+"/inventory/receive", headers=h, json=receipt)
        assert first.status_code == second.status_code == 200
        assert first.json()["on_hand"] == second.json()["on_hand"] == balance["on_hand"]+5
        assert c.post(BASE+"/inventory/receive", headers=h, json={**receipt, "quantity": 6}).status_code == 409
        assert c.post(BASE+"/inventory/receive", headers=h, json={**receipt, "quantity": 100000, "reference": "OVER-CAPACITY"}).status_code == 409
        p = payload(c, h)
        order = c.post(BASE+"/orders", headers=h, json=p).json()
        allocated = order["items"][0]
        b = next(b for b in c.get(BASE+"/inventory/balances", headers=h).json() if b["product_id"] == allocated["product_id"] and b["warehouse_id"] == allocated["warehouse_id"])
        assert c.patch(BASE+"/inventory/balances/"+b["id"], headers=h, json=dict(on_hand=0, reorder_point=40, reason="Count correction")).status_code == 409


def test_delayed_order_cannot_cancel_and_invalid_transition_rejected():
    with TestClient(app) as c:
        h = login(c)
        order = c.post(BASE+"/orders", headers=h, json=payload(c, h)).json()
        url = BASE+"/shipments/"+order["shipment"]["id"]+"/advance"
        assert c.post(url, headers=h, json=dict(status="delivered", location="GB", note="Skip test")).status_code == 409
        for status in ["picked", "in_transit", "delayed"]:
            assert c.post(url, headers=h, json=dict(status=status, location="GB", note="Test checkpoint")).status_code == 200
        assert c.post(BASE+"/orders/"+order["id"]+"/cancel", headers=h).status_code == 409
        report = c.get(BASE+"/analytics/detail", headers=h).json()
        assert report["shipping"]["currently_delayed"] == 1
        assert report["shipping"]["completion_percent"] == 0


@pytest.mark.parametrize("kind", ["inventory", "warehouses", "merchants", "deliveries", "financial", "orders", "forecast"])
def test_report_exports(kind):
    with TestClient(app) as c:
        r = c.get(BASE+"/reports/"+kind, headers=login(c))
        assert r.status_code == 200
        assert "text/csv" in r.headers["content-type"]
        assert "attachment" in r.headers["content-disposition"]


def test_csv_import_validation_atomicity_and_forecast_evaluation():
    with TestClient(app) as c:
        h = login(c)
        original = c.get(BASE+"/forecast/history.csv", headers=h).text
        invalid = "sku,warehouse_code,sale_date,quantity\nNT-NOISE-01,DXB-01,"+date.today().isoformat()+",9\nUNKNOWN,DXB-01,2026-01-01,3\n"
        assert c.post(BASE+"/forecast/import", headers=h, files={"file": ("bad.csv", invalid, "text/csv")}).status_code == 422
        assert c.get(BASE+"/forecast/history.csv", headers=h).text == original
        good = c.post(BASE+"/forecast/import", headers=h, files={"file": ("history.csv", original.encode("utf-8"), "text/csv")})
        assert good.status_code == 200, good.text
        assert good.json()["imported_rows"] == 1080
        forecast = c.post(BASE+"/forecast/run", headers=h, json={"horizon_days": 7})
        assert forecast.status_code == 200, forecast.text
        evaluation = c.get(BASE+"/forecast/evaluation", headers=h).json()
        assert len(evaluation["series"]) == 9
        for series in evaluation["series"]:
            assert series["train_end"] < series["test_start"]
            assert series["mae"] >= 0 and series["rmse"] >= series["mae"]-.001
            assert len(series["holdout"]) == series["test_days"]
        results = c.get(BASE+"/forecast/results", headers=h).json()
        assert len(results) == 63
        assert all(r["forecast_date"] > date.today().isoformat() for r in results)
        assert all(0 <= r["lower_bound"] <= r["predicted_demand"] <= r["upper_bound"] for r in results)


def test_merchant_cannot_edit_another_sellers_product():
    with TestClient(app) as c:
        admin = login(c)
        c.post(BASE+"/marketplace/merchants", headers=admin, json=dict(company_name="Other Seller", country_code="GB", email="seller2@example.test", password="SecureSeller123!"))
        merchant = login(c, "seller2@example.test", "SecureSeller123!")
        product = c.get(BASE+"/catalog/products", headers=admin).json()[0]
        assert c.patch(BASE+"/catalog/products/"+product["id"], headers=merchant, json=product).status_code == 403
        assert c.get(BASE+"/catalog/products", headers=merchant).json() == []


def test_rate_limit_response_retains_cors_and_security_headers(monkeypatch):
    from unittest.mock import AsyncMock
    import app.main as main
    monkeypatch.setattr(main.redis_client, "incr", AsyncMock(return_value=100000))
    with TestClient(app) as c:
        r = c.get(BASE+"/orders", headers={"Origin": "http://localhost:3000"})
        assert r.status_code == 429
        assert r.headers["access-control-allow-origin"] == "http://localhost:3000"
        assert r.headers["x-content-type-options"] == "nosniff"
        assert r.headers["retry-after"] == "60"
