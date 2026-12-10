from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import bcrypt
import pytest
from conftest import login_as
from sqlalchemy import select

from src.database import SessionFactory, engine
from src.models import Token, User

CUSTOM = {"description": "Шкаф в прихожую", "width_cm": 180, "height_cm": 240}


def add_table(client, customer, qty=1):
    return client.post("/cart/items", headers=customer, json={"product_id": 12, "qty": qty})


def create_order(client, customer):
    assert add_table(client, customer).status_code == 200
    result = client.post("/orders", headers=customer)
    assert result.status_code == 201
    return result.json()


def test_T_02_auth_hash_and_token(client, customer):
    with SessionFactory() as session:
        user = session.scalar(select(User).where(User.email == "client@example.com"))
        assert user.role == "client"
        assert bcrypt.checkpw(b"Client-demo-42", user.password_hash.encode())
        assert user.password_hash != "Client-demo-42"
        token = session.scalar(select(Token).where(Token.user_id == user.id))
        assert token.digest not in customer["Authorization"]
    assert client.get("/orders", headers=customer).status_code == 200
    assert (
        client.post(
            "/auth/register", json={"email": "CLIENT@example.com", "password": "Client-demo-42"}
        ).status_code
        == 409
    )
    assert (
        client.post(
            "/auth/login", json={"email": "client@example.com", "password": "Wrong-pass-42"}
        ).status_code
        == 401
    )


@pytest.mark.parametrize(
    "data",
    [
        {"email": "invalid", "password": "Client-demo-42"},
        {"email": "a@example.com", "password": "short"},
        {"email": "a@example.com", "password": "я" * 40},
        {"email": "a@example.com", "password": "Client-demo-42", "role": "manager"},
    ],
)
def test_T_02_invalid_registration(client, data):
    response = client.post("/auth/register", json=data)
    assert response.status_code == 400
    assert "password" not in response.text


def test_T_02_expired_and_fake_tokens(client, customer):
    with SessionFactory.begin() as session:
        for token in session.scalars(select(Token)):
            token.expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
    assert client.get("/orders", headers=customer).status_code == 401
    assert client.get("/orders", headers={"Authorization": "Bearer fake"}).status_code == 401


@pytest.mark.parametrize(
    "method,path,data",
    [
        ("GET", "/cart/items", None),
        ("POST", "/orders", None),
        ("GET", "/orders", None),
        ("POST", "/custom-requests", CUSTOM),
        ("GET", "/manager/orders", None),
    ],
)
def test_T_04_auth_required(client, method, path, data):
    assert client.request(method, path, json=data).status_code == 401


def test_T_05_cart_cannot_exceed_stock(client, customer):
    assert add_table(client, customer, 2).status_code == 200
    assert add_table(client, customer, 2).status_code == 400
    assert client.get("/cart/items", headers=customer).json()["items"] == [
        {"product_id": 12, "qty": 2}
    ]


@pytest.mark.parametrize(
    "data,code",
    [
        ({"product_id": 999, "qty": 1}, 404),
        ({"product_id": 12, "qty": 0}, 400),
        ({"product_id": 12, "qty": -1}, 400),
        ({"product_id": 12, "qty": 4}, 400),
        ({"product_id": 12, "qty": True}, 400),
    ],
)
def test_T_05_bad_cart_unchanged(client, customer, data, code):
    assert client.post("/cart/items", headers=customer, json=data).status_code == code
    assert client.get("/cart/items", headers=customer).json() == {"items": []}


def test_T_06_order_success_and_empty_error(client, customer):
    order = create_order(client, customer)
    assert order["status"] == "new" and order["total"] == 15000
    assert order["items"] == [{"product_id": 12, "qty": 1, "unit_price": 15000}]
    assert client.get("/cart/items", headers=customer).json() == {"items": []}
    assert client.get("/products").json()[0]["stock"] == 2
    response = client.post("/orders", headers=customer)
    assert response.status_code == 400 and response.json() == {"error": "корзина пуста"}
    assert len(client.get("/orders", headers=customer).json()["orders"]) == 1


def test_T_07_insufficient_stock_rolls_back(client, customer):
    other = login_as(client, "other@example.com")
    assert add_table(client, customer, 3).status_code == 200
    create_order(client, other)
    assert client.post("/orders", headers=customer).status_code == 400
    assert client.get("/orders", headers=customer).json()["orders"] == []
    assert client.get("/cart/items", headers=customer).json()["items"][0]["qty"] == 3
    assert client.get("/products").json()[0]["stock"] == 2


def test_T_08_user_isolation_and_persistence(client, customer):
    other = login_as(client, "other@example.com")
    create_order(client, customer)
    client.post("/custom-requests", headers=customer, json=CUSTOM)
    engine.dispose()
    assert len(client.get("/orders", headers=customer).json()["orders"]) == 1
    assert client.get("/orders", headers=other).json() == {"orders": [], "custom_requests": []}
    assert client.get("/cart/items", headers=other).json() == {"items": []}


@pytest.mark.parametrize(
    "field,value",
    [
        ("width_cm", "широкий"),
        ("width_cm", 0),
        ("height_cm", -1),
        ("description", ""),
        ("width_cm", True),
    ],
)
def test_T_09_bad_request_not_saved(client, customer, field, value):
    response = client.post("/custom-requests", headers=customer, json={**CUSTOM, field: value})
    assert response.status_code == 400 and "error" in response.json()
    assert client.get("/orders", headers=customer).json()["custom_requests"] == []


def test_T_10_manager_permission(client, customer, staff):
    assert client.get("/manager/orders", headers=customer).status_code == 403
    assert (
        client.patch(
            "/manager/orders/1", headers=customer, json={"status": "cancelled"}
        ).status_code
        == 403
    )
    assert (
        client.patch(
            "/manager/custom-requests/1", headers=customer, json={"decision": "reject"}
        ).status_code
        == 403
    )
    result = client.get("/manager/orders", headers=staff)
    assert result.status_code == 200
    assert "password_hash" not in result.text
    assert any(c["email"] == "client@example.com" for c in result.json()["clients"])


def test_T_11_approve_updates_parameters_once(client, customer, staff):
    request = client.post("/custom-requests", headers=customer, json=CUSTOM).json()
    path = f"/manager/custom-requests/{request['request_id']}"
    assert client.patch(path, headers=staff, json={"decision": "approve"}).status_code == 400
    result = client.patch(
        path,
        headers=staff,
        json={
            "decision": "approve",
            "price": 25000,
            "width_cm": 185,
            "manager_note": "Уточнили ширину",
        },
    )
    assert result.status_code == 200
    assert result.json()["status"] == "approved" and result.json()["width_cm"] == 185
    assert (
        client.patch(path, headers=staff, json={"decision": "approve", "price": 25000}).status_code
        == 409
    )
    own = client.get("/orders", headers=customer).json()
    assert len(own["orders"]) == 1 and own["orders"][0]["total"] == 25000
    assert own["orders"][0]["custom_request_id"] == request["request_id"]


def test_T_12_reject_creates_no_order(client, customer, staff):
    request = client.post("/custom-requests", headers=customer, json=CUSTOM).json()
    result = client.patch(
        f"/manager/custom-requests/{request['request_id']}",
        headers=staff,
        json={"decision": "reject", "manager_note": "Размеры недоступны"},
    )
    assert result.json()["status"] == "rejected"
    assert client.get("/orders", headers=customer).json()["orders"] == []


def test_T_13_order_transitions(client, customer, staff):
    order = create_order(client, customer)
    path = f"/manager/orders/{order['order_id']}"
    assert client.patch(path, headers=staff, json={"status": "completed"}).status_code == 409
    assert client.patch(path, headers=staff, json={"status": "unknown"}).status_code == 400
    for status in ("in_progress", "ready", "completed"):
        assert client.patch(path, headers=staff, json={"status": status}).status_code == 200
        assert client.get("/orders", headers=customer).json()["orders"][0]["status"] == status
    assert client.patch(path, headers=staff, json={"status": "new"}).status_code == 409


def test_T_14_cancel_returns_stock_once(client, customer, staff):
    order = create_order(client, customer)
    path = f"/manager/orders/{order['order_id']}"
    assert client.patch(path, headers=staff, json={"status": "cancelled"}).status_code == 200
    assert client.patch(path, headers=staff, json={"status": "cancelled"}).status_code == 409
    assert client.get("/products").json()[0]["stock"] == 3


def test_T_15_missing_objects(client, staff):
    assert (
        client.patch("/manager/orders/999", headers=staff, json={"status": "cancelled"}).status_code
        == 404
    )
    assert (
        client.patch(
            "/manager/custom-requests/999", headers=staff, json={"decision": "reject"}
        ).status_code
        == 404
    )


def test_T_16_concurrent_checkout_no_oversell(client, customer):
    other = login_as(client, "other@example.com")
    assert add_table(client, customer, 3).status_code == 200
    assert add_table(client, other, 3).status_code == 200
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(
            pool.map(lambda h: client.post("/orders", headers=h).status_code, [customer, other])
        )
    assert sorted(results) == [201, 400]
    assert client.get("/products").json()[0]["stock"] == 0


def test_T_17_concurrent_same_cart_once(client, customer):
    assert add_table(client, customer).status_code == 200
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(
            pool.map(lambda _: client.post("/orders", headers=customer).status_code, range(2))
        )
    assert sorted(results) == [201, 400]
    assert len(client.get("/orders", headers=customer).json()["orders"]) == 1


def test_T_18_malformed_json(client, customer):
    response = client.post(
        "/custom-requests",
        headers={**customer, "Content-Type": "application/json"},
        content="{broken",
    )
    assert response.status_code == 400
    assert client.get("/orders", headers=customer).json()["custom_requests"] == []
