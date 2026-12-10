from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

app = FastAPI()

products = [
    {"id": 12, "name": "Стол обеденный", "price": 15000, "stock": 3},
    {"id": 13, "name": "Стул деревянный", "price": 4500, "stock": 12},
]
orders = []
cart = []


class CartItem(BaseModel):
    product_id: int
    qty: int = Field(gt=0)


class CustomRequest(BaseModel):
    description: str = Field(min_length=3)
    width_cm: int = Field(gt=0)
    height_cm: int = Field(gt=0)

@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/products")
def get_products():
    return products


@app.post("/cart/items")
def add_cart_item(item: CartItem):
    product = next((p for p in products if p["id"] == item.product_id), None)
    if product is None:
        raise HTTPException(status_code=404, detail="товар не найден")
    if item.qty > product["stock"]:
        raise HTTPException(status_code=400, detail="недостаточно товара")
    cart.append(item.model_dump())
    return {"items": cart}


@app.post("/orders", status_code=201)
def create_order():
    if not cart:
        raise HTTPException(status_code=400, detail="корзина пуста")
    items = list(cart)
    total = sum(next(p["price"] for p in products if p["id"] == i["product_id"]) * i["qty"] for i in items)
    order = {"order_id": len(orders) + 1, "status": "new", "items": items, "total": total}
    orders.append(order)
    cart.clear()
    return order


@app.post("/custom-requests", status_code=201)
def create_custom_request(request: CustomRequest):
    return {"request_id": 1, "status": "pending_review", **request.model_dump()}
