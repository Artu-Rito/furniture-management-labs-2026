from src.main import add_cart_item, cart, create_order, get_products, health, orders
from src.main import CartItem


def test_health_returns_ok():
    assert health() == {'status': 'ok'}


def test_order_clears_cart():
    cart.clear()
    orders.clear()
    add_cart_item(CartItem(product_id=12, qty=1))

    order = create_order()

    assert order['status'] == 'new'
    assert order['total'] == 15000
    assert cart == []


def test_products_are_available():
    assert get_products()[0]['name'] == 'Стол обеденный'
