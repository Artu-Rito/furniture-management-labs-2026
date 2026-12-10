import bcrypt
from fastapi import Depends, FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from src import services
from src.database import get_session
from src.models import CustomRequest, Order, Product, User
from src.schemas import CartItem, Credentials, CustomInput, Decision, StatusUpdate
from src.security import current_user, hash_password, issue_token, manager

app = FastAPI(title="Furniture Management System", version="1.0.0")


@app.exception_handler(HTTPException)
async def http_error(request, exc):
    return JSONResponse(status_code=exc.status_code, content={"error": exc.detail})


@app.exception_handler(RequestValidationError)
async def validation_error(request, exc):
    # FR-6: не возвращаем исходное тело запроса, в нём может быть пароль.
    return JSONResponse(status_code=400, content={"error": "некорректные данные запроса"})


@app.get("/health")
def health(session: Session = Depends(get_session)):
    session.execute(text("SELECT 1"))
    return {"status": "ok"}


@app.post("/auth/register", status_code=201)
def register(data: Credentials, session: Session = Depends(get_session)):
    user = User(email=data.email, password_hash=hash_password(data.password), role="client")
    try:
        with session.begin_nested():
            session.add(user)
            session.flush()
    except IntegrityError:
        raise HTTPException(409, "пользователь уже зарегистрирован") from None
    return {"user_id": user.id, "email": user.email, "role": user.role}


@app.post("/auth/login")
def login(data: Credentials, session: Session = Depends(get_session)):
    user = session.scalar(select(User).where(User.email == data.email))
    if user is None or not bcrypt.checkpw(data.password.encode(), user.password_hash.encode()):
        raise HTTPException(401, "неверный email или пароль")
    return issue_token(session, user)


@app.get("/products")
def products(session: Session = Depends(get_session)):
    return [
        {"id": p.id, "name": p.name, "price": p.price, "stock": p.stock}
        for p in session.scalars(select(Product).order_by(Product.id))
    ]


@app.get("/cart/items")
def cart(user: User = Depends(current_user), session: Session = Depends(get_session)):
    return services.cart_view(session, user)


@app.post("/cart/items")
def add_cart_item(
    item: CartItem, user: User = Depends(current_user), session: Session = Depends(get_session)
):
    return services.add_item(session, user, item)


@app.post("/orders", status_code=201)
def create_order(user: User = Depends(current_user), session: Session = Depends(get_session)):
    return services.checkout(session, user)


@app.get("/orders")
def my_orders(user: User = Depends(current_user), session: Session = Depends(get_session)):
    return {
        "orders": [
            services.order_view(o)
            for o in session.scalars(
                select(Order).where(Order.user_id == user.id).order_by(Order.id)
            )
        ],
        "custom_requests": [
            services.request_view(r)
            for r in session.scalars(
                select(CustomRequest)
                .where(CustomRequest.user_id == user.id)
                .order_by(CustomRequest.id)
            )
        ],
    }


@app.post("/custom-requests", status_code=201)
def create_request(
    data: CustomInput, user: User = Depends(current_user), session: Session = Depends(get_session)
):
    request = CustomRequest(user_id=user.id, **data.model_dump())
    session.add(request)
    session.flush()
    return services.request_view(request)


@app.get("/manager/orders")
def all_orders(user: User = Depends(manager), session: Session = Depends(get_session)):
    return {
        "orders": [
            services.order_view(o) for o in session.scalars(select(Order).order_by(Order.id))
        ],
        "custom_requests": [
            services.request_view(r)
            for r in session.scalars(select(CustomRequest).order_by(CustomRequest.id))
        ],
        "clients": [
            {"user_id": u.id, "email": u.email}
            for u in session.scalars(select(User).where(User.role == "client").order_by(User.id))
        ],
    }


@app.patch("/manager/custom-requests/{request_id}")
def process_request(
    request_id: int,
    data: Decision,
    user: User = Depends(manager),
    session: Session = Depends(get_session),
):
    return services.decide_request(session, request_id, data)


@app.patch("/manager/orders/{order_id}")
def update_order(
    order_id: int,
    data: StatusUpdate,
    user: User = Depends(manager),
    session: Session = Depends(get_session),
):
    return services.change_status(session, order_id, data.status)
