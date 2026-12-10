import os

from sqlalchemy import select

from src.database import SessionFactory
from src.models import Product, User
from src.schemas import Credentials
from src.security import hash_password


def seed(session, email=None, password=None):
    if not session.get(Product, 12):
        session.add(Product(id=12, name="Стол обеденный", price=15000, stock=3))
    if not session.get(Product, 13):
        session.add(Product(id=13, name="Стул деревянный", price=4500, stock=12))
    if email and password:
        credentials = Credentials(email=email, password=password)
        if not session.scalar(select(User).where(User.email == credentials.email)):
            session.add(
                User(
                    email=credentials.email,
                    password_hash=hash_password(credentials.password),
                    role="manager",
                )
            )


if __name__ == "__main__":
    with SessionFactory.begin() as session:
        seed(session, os.environ.get("MANAGER_EMAIL"), os.environ.get("MANAGER_PASSWORD"))
