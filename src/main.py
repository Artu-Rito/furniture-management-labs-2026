from typing import Annotated
import os
import bcrypt
from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

app = FastAPI(title="Furniture Management System")
products = [{"id": 12, "name": "Стол обеденный", "price": 15000, "stock": 3}, {"id": 13, "name": "Стул деревянный", "price": 4500, "stock": 12}]
users, tokens, carts, orders, custom_requests = {}, {}, {}, [], []

manager_email = os.getenv("MANAGER_EMAIL")
manager_password = os.getenv("MANAGER_PASSWORD")
if manager_email and manager_password:
    users[manager_email] = {"email": manager_email, "role": "manager", "password_hash": bcrypt.hashpw(manager_password.encode(), bcrypt.gensalt()).decode()}

class Credentials(BaseModel):
    email: str
    password: str = Field(min_length=6)
class CartItem(BaseModel):
    product_id: int
    qty: int = Field(gt=0)
class CustomRequest(BaseModel):
    description: str = Field(min_length=3)
    width_cm: int = Field(gt=0)
    height_cm: int = Field(gt=0)
class RequestDecision(BaseModel):
    decision: str
    price: int | None = Field(default=None, ge=0)
class OrderStatus(BaseModel):
    status: str

def _token(email):
    value = f"{email}:{len(tokens) + 1}"
    tokens[value] = email
    return value
def current_user(authorization: Annotated[str | None, Header()] = None):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "требуется авторизация")
    user = users.get(tokens.get(authorization.removeprefix("Bearer ")))
    if not user:
        raise HTTPException(401, "недействительный токен")
    return user
def manager(user=Depends(current_user)):
    if user["role"] != "manager":
        raise HTTPException(403, "нужна роль менеджера")
    return user

@app.get("/health")
def health(): return {"status": "ok"}
@app.post("/auth/register", status_code=201)
def register(credentials: Credentials):
    if credentials.email in users: raise HTTPException(409, "пользователь уже зарегистрирован")
    users[credentials.email] = {"email": credentials.email, "role": "client", "password_hash": bcrypt.hashpw(credentials.password.encode(), bcrypt.gensalt()).decode()}
    return {"email": credentials.email, "role": "client"}
@app.post("/auth/login")
def login(credentials: Credentials):
    user = users.get(credentials.email)
    if not user or not bcrypt.checkpw(credentials.password.encode(), user["password_hash"].encode()): raise HTTPException(401, "неверный email или пароль")
    return {"access_token": _token(credentials.email), "token_type": "bearer"}
@app.get("/products")
def get_products(): return products
@app.get("/cart/items")
def get_cart(user=Depends(current_user)): return {"items": carts.get(user["email"], [])}
@app.post("/cart/items")
def add_cart_item(item: CartItem, user=Depends(current_user)):
    product = next((p for p in products if p["id"] == item.product_id), None)
    if product is None: raise HTTPException(404, "товар не найден")
    if item.qty > product["stock"]: raise HTTPException(400, "недостаточно товара")
    cart = carts.setdefault(user["email"], []); cart.append(item.model_dump()); return {"items": cart}
@app.post("/orders", status_code=201)
def create_order(user=Depends(current_user)):
    cart = carts.get(user["email"], [])
    if not cart: raise HTTPException(400, "корзина пуста")
    items = list(cart); total = sum(next(p["price"] for p in products if p["id"] == i["product_id"]) * i["qty"] for i in items)
    order = {"order_id": len(orders) + 1, "user_email": user["email"], "status": "new", "items": items, "total": total}; orders.append(order); carts[user["email"]] = []; return order
@app.get("/orders")
def get_orders(user=Depends(current_user)):
    return {"orders": [o for o in orders if o["user_email"] == user["email"]], "custom_requests": [r for r in custom_requests if r["user_email"] == user["email"]]}
@app.post("/custom-requests", status_code=201)
def create_custom_request(request: CustomRequest, user=Depends(current_user)):
    result = {"request_id": len(custom_requests) + 1, "user_email": user["email"], "status": "pending_review", **request.model_dump()}; custom_requests.append(result); return result
@app.get("/manager/orders")
def manager_overview(user=Depends(manager)): return {"orders": orders, "custom_requests": custom_requests}
@app.patch("/manager/custom-requests/{request_id}")
def decide_custom_request(request_id: int, decision: RequestDecision, user=Depends(manager)):
    request = next((r for r in custom_requests if r["request_id"] == request_id), None)
    if request is None: raise HTTPException(404, "заявка не найдена")
    if decision.decision not in {"approve", "reject"}: raise HTTPException(400, "решение должно быть approve или reject")
    request["status"] = "approved" if decision.decision == "approve" else "rejected"; request["price"] = decision.price
    if decision.decision == "approve": orders.append({"order_id": len(orders) + 1, "user_email": request["user_email"], "status": "new", "items": [], "total": decision.price or 0, "custom_request_id": request_id})
    return request
@app.patch("/manager/orders/{order_id}")
def update_order(order_id: int, update: OrderStatus, user=Depends(manager)):
    if update.status not in {"new", "in_progress", "ready", "completed", "cancelled"}: raise HTTPException(400, "неизвестный статус")
    order = next((o for o in orders if o["order_id"] == order_id), None)
    if order is None: raise HTTPException(404, "заказ не найден")
    order["status"] = update.status; return order
