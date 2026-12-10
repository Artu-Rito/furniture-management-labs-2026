import src.main as main
from src.main import CartItem, Credentials, CustomRequest, RequestDecision, OrderStatus


def test_health_returns_ok():
    assert main.health() == {'status': 'ok'}


def test_order_clears_cart():
    main.users.clear(); main.tokens.clear(); main.carts.clear(); main.orders.clear(); main.custom_requests.clear()
    main.register(Credentials(email='client@example.com', password='secret1'))
    user = main.users['client@example.com']
    main.add_cart_item(CartItem(product_id=12, qty=1), user)

    order = main.create_order(user)

    assert order['status'] == 'new'
    assert order['total'] == 15000
    assert main.carts['client@example.com'] == []


def test_products_are_available():
    assert main.get_products()[0]['name'] == 'Стол обеденный'

def test_client_and_manager_flow():
    main.users.clear(); main.tokens.clear(); main.carts.clear(); main.orders.clear(); main.custom_requests.clear()
    main.register(Credentials(email='client@example.com', password='secret1'))
    main.users['manager@example.com'] = {'email': 'manager@example.com', 'role': 'manager', 'password_hash': main.users['client@example.com']['password_hash']}
    client = main.users['client@example.com']; manager = main.users['manager@example.com']
    request = main.create_custom_request(CustomRequest(description='Шкаф', width_cm=100, height_cm=200), client)
    assert request['status'] == 'pending_review'
    approved = main.decide_custom_request(request['request_id'], RequestDecision(decision='approve', price=25000), manager)
    assert approved['status'] == 'approved'
    assert main.get_orders(client)['orders'][0]['total'] == 25000
    updated = main.update_order(1, OrderStatus(status='ready'), manager)
    assert updated['status'] == 'ready'
