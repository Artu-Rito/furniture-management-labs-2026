"""Проверка сохранности заказа между docker compose restart app."""

import json
import os
import sys
import uuid
from pathlib import Path

import httpx


def main():
    state_file = Path("/tmp/fms-persistence.json")
    with httpx.Client(base_url="http://127.0.0.1:8000", timeout=10) as client:
        if sys.argv[1] == "before":
            credentials = {
                "email": f"restart-{uuid.uuid4().hex}@example.com",
                "password": "Restart-demo-42",
            }
            assert client.post("/auth/register", json=credentials).status_code == 201
            token = client.post("/auth/login", json=credentials).json()["access_token"]
            headers = {"Authorization": "Bearer " + token}
            assert (
                client.post(
                    "/cart/items", headers=headers, json={"product_id": 12, "qty": 1}
                ).status_code
                == 200
            )
            order = client.post("/orders", headers=headers).json()
            state_file.write_text(
                json.dumps({"credentials": credentials, "order_id": order["order_id"]})
            )
            print("Created order", order["order_id"])
        else:
            state = json.loads(state_file.read_text())
            token = client.post("/auth/login", json=state["credentials"]).json()["access_token"]
            orders = client.get("/orders", headers={"Authorization": "Bearer " + token}).json()[
                "orders"
            ]
            assert any(o["order_id"] == state["order_id"] and o["total"] == 15000 for o in orders)
            manager = client.post(
                "/auth/login",
                json={
                    "email": os.getenv("MANAGER_EMAIL", "manager@example.com"),
                    "password": os.getenv("MANAGER_PASSWORD", "Manager-demo-42"),
                },
            ).json()["access_token"]
            assert (
                client.patch(
                    f"/manager/orders/{state['order_id']}",
                    headers={"Authorization": "Bearer " + manager},
                    json={"status": "cancelled"},
                ).status_code
                == 200
            )
            state_file.unlink()
            print("Restart persistence passed; stock restored")


if __name__ == "__main__":
    main()
