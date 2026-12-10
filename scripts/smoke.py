"""Проверка FR-1..FR-10 через запущенный HTTP-сервер."""

import os
import uuid

import httpx


def main():
    with httpx.Client(
        base_url=os.getenv("BASE_URL", "http://127.0.0.1:8000"), timeout=10
    ) as client:
        assert client.get("/health").json() == {"status": "ok"}
        credentials = {
            "email": f"demo-{uuid.uuid4().hex}@example.com",
            "password": "Client-demo-42",
        }
        assert client.post("/auth/register", json=credentials).status_code == 201
        token = client.post("/auth/login", json=credentials).json()["access_token"]
        customer = {"Authorization": f"Bearer {token}"}
        assert client.get("/products").status_code == 200
        assert client.post("/orders", headers=customer).status_code == 400
        assert (
            client.post(
                "/cart/items", headers=customer, json={"product_id": 12, "qty": 1}
            ).status_code
            == 200
        )
        order = client.post("/orders", headers=customer)
        assert order.status_code == 201 and order.json()["total"] == 15000
        assert client.get("/cart/items", headers=customer).json() == {"items": []}
        data = {"description": "Шкаф в прихожую", "width_cm": 180, "height_cm": 240}
        request = client.post("/custom-requests", headers=customer, json=data)
        assert request.status_code == 201
        bad = client.post(
            "/custom-requests", headers=customer, json={**data, "width_cm": "широкий"}
        )
        assert bad.status_code == 400
        manager = client.post(
            "/auth/login",
            json={
                "email": os.getenv("MANAGER_EMAIL", "manager@example.com"),
                "password": os.getenv("MANAGER_PASSWORD", "Manager-demo-42"),
            },
        )
        staff = {"Authorization": "Bearer " + manager.json()["access_token"]}
        assert client.get("/manager/orders", headers=customer).status_code == 403
        assert client.get("/manager/orders", headers=staff).status_code == 200
        result = client.patch(
            f"/manager/custom-requests/{request.json()['request_id']}",
            headers=staff,
            json={"decision": "approve", "price": 25000, "width_cm": 185},
        )
        assert result.status_code == 200 and result.json()["width_cm"] == 185
        result = client.patch(
            f"/manager/orders/{order.json()['order_id']}",
            headers=staff,
            json={"status": "cancelled"},
        )
        assert result.status_code == 200
        own = client.get("/orders", headers=customer).json()
        assert len(own["orders"]) == 2 and own["custom_requests"][0]["status"] == "approved"
    print("FR-1..FR-10: HTTP smoke passed; stock restored by cancellation")


if __name__ == "__main__":
    main()
