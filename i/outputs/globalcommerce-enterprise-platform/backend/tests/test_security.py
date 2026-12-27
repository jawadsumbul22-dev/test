from fastapi.testclient import TestClient  # noqa: E402
from app.main import app  # noqa: E402


def test_protected_endpoints_require_token():
    with TestClient(app) as client:
        response = client.get("/api/v1/orders")
        assert response.status_code == 401
        assert response.headers["x-content-type-options"] == "nosniff"
        assert response.headers["x-frame-options"] == "DENY"


def test_incorrect_password_is_rejected():
    with TestClient(app) as client:
        response = client.post("/api/v1/auth/token", data={"username": "admin@globalcommerce.local", "password": "wrong"})
        assert response.status_code == 401
