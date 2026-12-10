import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from src.database import SessionFactory, engine
from src.main import app
from src.models import User
from src.security import hash_password
from src.seed import seed


@pytest.fixture(scope="session")
def password_hash():
    return hash_password("Manager-demo-42")


@pytest.fixture(autouse=True)
def reset_database(password_hash):
    if not os.environ.get("DATABASE_URL", "").endswith("/fms_test"):
        pytest.fail(
            "Tests require the isolated fms_test database; use docker compose run --build --rm -T tests"
        )
    with engine.begin() as connection:
        connection.execute(
            text(
                "TRUNCATE order_items, orders, custom_requests, cart_entries, tokens, products, users RESTART IDENTITY CASCADE"
            )
        )
    with SessionFactory.begin() as session:
        seed(session)
        session.add(User(email="manager@example.com", role="manager", password_hash=password_hash))
    yield


@pytest.fixture
def client():
    with TestClient(app) as client:
        yield client


def login_as(client, email="client@example.com"):
    credentials = {"email": email, "password": "Client-demo-42"}
    response = client.post("/auth/register", json=credentials)
    assert response.status_code == 201
    token = client.post("/auth/login", json=credentials).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def customer(client):
    return login_as(client)


@pytest.fixture
def staff(client):
    response = client.post(
        "/auth/login", json={"email": "manager@example.com", "password": "Manager-demo-42"}
    )
    assert response.status_code == 200
    return {"Authorization": "Bearer " + response.json()["access_token"]}
