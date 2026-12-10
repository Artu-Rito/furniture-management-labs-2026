from fastapi import HTTPException
from sqlalchemy import select

from src.models import CartEntry, CustomRequest, Order, OrderItem, Product, User

TRANSITIONS = {
    "new": {"in_progress", "cancelled"},
    "in_progress": {"ready", "cancelled"},
    "ready": {"completed"},
    "completed": set(),
    "cancelled": set(),
}


def order_view(order):
    return {
        "order_id": order.id,
        "user_id": order.user_id,
        "status": order.status,
        "items": [
            {"product_id": i.product_id, "qty": i.qty, "unit_price": i.unit_price}
            for i in sorted(order.items, key=lambda x: x.product_id)
        ],
        "total": order.total,
        "custom_request_id": order.custom_request_id,
    }


def request_view(request):
    return {
        "request_id": request.id,
        "user_id": request.user_id,
        "status": request.status,
        "description": request.description,
        "width_cm": request.width_cm,
        "height_cm": request.height_cm,
        "price": request.price,
        "manager_note": request.manager_note,
    }


def cart_view(session, user):
    items = session.scalars(
        select(CartEntry).where(CartEntry.user_id == user.id).order_by(CartEntry.product_id)
    )
    return {"items": [{"product_id": i.product_id, "qty": i.qty} for i in items]}


def lock_cart(session, user):
    # FR-4/FR-5: операции с одной корзиной выполняются последовательно.
    session.execute(select(User).where(User.id == user.id).with_for_update())


def add_item(session, user, item):
    lock_cart(session, user)
    product = session.get(Product, item.product_id)
    if product is None:
        raise HTTPException(404, "товар не найден")
    entry = session.get(CartEntry, (user.id, product.id))
    quantity = item.qty + (entry.qty if entry else 0)
    if quantity > product.stock:
        raise HTTPException(400, "недостаточно товара")
    if entry:
        entry.qty = quantity
    else:
        session.add(CartEntry(user_id=user.id, product_id=product.id, qty=quantity))
    session.flush()
    return cart_view(session, user)


def checkout(session, user):
    lock_cart(session, user)
    entries = list(
        session.scalars(
            select(CartEntry).where(CartEntry.user_id == user.id).order_by(CartEntry.product_id)
        )
    )
    if not entries:
        raise HTTPException(400, "корзина пуста")
    products = {
        p.id: p
        for p in session.scalars(
            select(Product)
            .where(Product.id.in_([i.product_id for i in entries]))
            .order_by(Product.id)
            .with_for_update()
        )
    }
    if any(products[i.product_id].stock < i.qty for i in entries):
        raise HTTPException(400, "недостаточно товара")
    order = Order(
        user_id=user.id,
        status="new",
        total=sum(products[i.product_id].price * i.qty for i in entries),
    )
    for item in entries:
        product = products[item.product_id]
        product.stock -= item.qty
        order.items.append(OrderItem(product_id=product.id, qty=item.qty, unit_price=product.price))
        session.delete(item)
    session.add(order)
    session.flush()
    return order_view(order)


def decide_request(session, request_id, decision):
    request = session.scalar(
        select(CustomRequest).where(CustomRequest.id == request_id).with_for_update()
    )
    if request is None:
        raise HTTPException(404, "заявка не найдена")
    if request.status != "pending_review":
        raise HTTPException(409, "заявка уже обработана")
    for field in ("description", "width_cm", "height_cm", "manager_note"):
        value = getattr(decision, field)
        if value is not None:
            setattr(request, field, value)
    request.status = "approved" if decision.decision == "approve" else "rejected"
    request.price = decision.price if decision.decision == "approve" else None
    if decision.decision == "approve":
        session.add(
            Order(
                user_id=request.user_id,
                status="new",
                total=decision.price,
                custom_request_id=request.id,
            )
        )
    session.flush()
    return request_view(request)


def change_status(session, order_id, status):
    order = session.scalar(select(Order).where(Order.id == order_id).with_for_update())
    if order is None:
        raise HTTPException(404, "заказ не найден")
    if status not in TRANSITIONS[order.status]:
        raise HTTPException(409, "недопустимый переход статуса")
    if status == "cancelled":
        products = {
            p.id: p
            for p in session.scalars(
                select(Product)
                .where(Product.id.in_([i.product_id for i in order.items]))
                .order_by(Product.id)
                .with_for_update()
            )
        }
        for item in order.items:
            products[item.product_id].stock += item.qty
    order.status = status
    session.flush()
    return order_view(order)
