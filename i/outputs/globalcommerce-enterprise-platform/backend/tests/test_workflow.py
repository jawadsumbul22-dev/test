import pytest

from fastapi.testclient import TestClient  # noqa: E402
from app.main import app  # noqa: E402


def auth_headers(client: TestClient) -> dict[str, str]:
    response = client.post("/api/v1/auth/token", data={"username": "admin@globalcommerce.local", "password": "Admin123!"})
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_complete_cross_border_workflow():
    with TestClient(app) as client:
        headers = auth_headers(client)
        assert client.get("/health").json()["status"] == "healthy"

        customers = client.get("/api/v1/customers", headers=headers).json()
        products = client.get("/api/v1/catalog/products", headers=headers).json()
        assert customers and products

        create = client.post(
            "/api/v1/orders",
            headers=headers,
            json={
                "customer_id": customers[0]["id"],
                "destination_country": "GB",
                "currency": "GBP",
                "idempotency_key": "pytest-complete-workflow-001",
                "items": [{"product_id": products[0]["id"], "quantity": 2}],
            },
        )
        assert create.status_code == 201, create.text
        order = create.json()
        assert order["status"] == "confirmed"
        assert order["payment_status"] == "authorized"
        assert order["payment"]["transaction_reference"].startswith("SIM-")
        assert order["shipment"]["status"] == "created"

        shipment_id = order["shipment"]["id"]
        for status in ["picked", "in_transit", "customs_clearance", "out_for_delivery", "delivered"]:
            response = client.post(
                f"/api/v1/shipments/{shipment_id}/advance",
                headers=headers,
                json={"status": status, "location": "Test checkpoint", "note": f"Advanced to {status}."},
            )
            assert response.status_code == 200, response.text

        final_order = client.get(f"/api/v1/orders/{order['id']}", headers=headers).json()
        assert final_order["status"] == "delivered"
        assert final_order["payment_status"] == "captured"

        repeated_delivery = client.post(
            f"/api/v1/shipments/{shipment_id}/advance",
            headers=headers,
            json={"status": "delivered", "location": "Test checkpoint", "note": "Duplicate delivery."},
        )
        assert repeated_delivery.status_code == 409

        dashboard = client.get("/api/v1/dashboard/summary", headers=headers)
        assert dashboard.status_code == 200
        dashboard_data = dashboard.json()
        assert dashboard_data["total_orders"] >= 1
        balances = client.get("/api/v1/inventory/balances", headers=headers).json()
        assert dashboard_data["inventory_on_hand"] == sum(item["on_hand"] for item in balances)
        assert dashboard_data["inventory_reserved"] == sum(item["reserved"] for item in balances)
        assert dashboard_data["inventory_available"] == sum(item["available"] for item in balances)
        listed_orders = client.get("/api/v1/orders", headers=headers).json()
        assert dashboard_data["total_orders"] == len(listed_orders)
        assert dashboard_data["total_orders"] == sum(dashboard_data[key] for key in ["confirmed_orders", "fulfilling_orders", "shipped_orders", "delivered_orders", "cancelled_orders"])
        expected_gmv_usd = sum(order["total_amount"] / order["exchange_rate"] for order in listed_orders if order["status"] != "cancelled")
        assert dashboard_data["gross_merchandise_value"] == pytest.approx(expected_gmv_usd, abs=0.01)

        monitoring = client.get("/api/v1/monitoring/summary", headers=headers)
        assert monitoring.status_code == 200
        assert monitoring.json()["api_status"] == "healthy"
        assert monitoring.json()["metrics_status"] in {"live", "warming_up", "unavailable"}
        assert "request_rate_history" in monitoring.json()
        assert "latency_history" in monitoring.json()
        assert "error_rate_history" in monitoring.json()


def test_order_idempotency_and_forecasting():
    with TestClient(app) as client:
        headers = auth_headers(client)
        customers = client.get("/api/v1/customers", headers=headers).json()
        products = client.get("/api/v1/catalog/products", headers=headers).json()
        payload = {
            "customer_id": customers[0]["id"],
            "destination_country": "AE",
            "currency": "AED",
            "idempotency_key": "pytest-idempotent-order-002",
            "items": [{"product_id": products[1]["id"], "quantity": 1}],
        }
        first = client.post("/api/v1/orders", headers=headers, json=payload)
        second = client.post("/api/v1/orders", headers=headers, json=payload)
        assert first.status_code == second.status_code == 201
        assert first.json()["id"] == second.json()["id"]

        forecast = client.post("/api/v1/forecast/run", headers=headers, json={"horizon_days": 7})
        assert forecast.status_code == 200, forecast.text
        assert len(forecast.json()) == 9
        assert all(item["recommended_quantity"] >= 0 for item in forecast.json())


def test_inventory_reservation_movement_and_cancellation_release():
    with TestClient(app) as client:
        headers = auth_headers(client)
        customers = client.get("/api/v1/customers", headers=headers).json()
        products = client.get("/api/v1/catalog/products", headers=headers).json()
        product_id = products[0]["id"]
        before = {
            row["id"]: row
            for row in client.get("/api/v1/inventory/balances", headers=headers).json()
            if row["product_id"] == product_id
        }

        create = client.post(
            "/api/v1/orders",
            headers=headers,
            json={
                "customer_id": customers[0]["id"],
                "destination_country": "DE",
                "currency": "EUR",
                "idempotency_key": "pytest-reserve-cancel-003",
                "items": [{"product_id": product_id, "quantity": 3}],
            },
        )
        assert create.status_code == 201, create.text
        order = create.json()
        allocated = order["items"][0]
        balance_id = next(
            row_id for row_id, row in before.items()
            if row["warehouse_id"] == allocated["warehouse_id"]
        )
        after_create = {
            row["id"]: row for row in client.get("/api/v1/inventory/balances", headers=headers).json()
        }
        assert after_create[balance_id]["reserved"] == before[balance_id]["reserved"] + 3
        assert after_create[balance_id]["available"] == before[balance_id]["available"] - 3

        movements = client.get("/api/v1/inventory/movements", headers=headers)
        assert movements.status_code == 200
        assert any(item["reference"] == order["order_number"] and item["movement_type"] == "reservation" for item in movements.json())

        cancelled = client.post(f"/api/v1/orders/{order['id']}/cancel", headers=headers)
        assert cancelled.status_code == 200, cancelled.text
        assert cancelled.json()["status"] == "cancelled"
        assert cancelled.json()["payment_status"] == "refunded"
        after_cancel = {
            row["id"]: row for row in client.get("/api/v1/inventory/balances", headers=headers).json()
        }
        assert after_cancel[balance_id]["reserved"] == before[balance_id]["reserved"]
        assert after_cancel[balance_id]["available"] == before[balance_id]["available"]
        movements = client.get("/api/v1/inventory/movements", headers=headers).json()
        assert any(item["reference"] == order["order_number"] and item["movement_type"] == "release" for item in movements)

