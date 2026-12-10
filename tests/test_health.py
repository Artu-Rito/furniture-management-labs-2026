def test_T_01_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_T_03_catalog(client):
    response = client.get("/products")
    assert response.status_code == 200
    assert response.json()[0] == {"id": 12, "name": "Стол обеденный", "price": 15000, "stock": 3}
