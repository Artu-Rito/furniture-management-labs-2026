import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Credentials(Input):
    email: str = Field(max_length=254)
    password: str = Field(min_length=8, max_length=72)

    @field_validator("email")
    @classmethod
    def validate_email(cls, value):
        if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", value):
            raise ValueError("некорректный email")
        return value.lower()

    @field_validator("password")
    @classmethod
    def validate_password(cls, value):
        if len(value.encode("utf-8")) > 72:
            raise ValueError("пароль длиннее 72 байт")
        return value


class CartItem(Input):
    product_id: int = Field(gt=0, strict=True)
    qty: int = Field(gt=0, le=10000, strict=True)


class CustomInput(Input):
    description: str = Field(min_length=3, max_length=2000)
    width_cm: int = Field(gt=0, le=10000, strict=True)
    height_cm: int = Field(gt=0, le=10000, strict=True)


class Decision(Input):
    decision: Literal["approve", "reject"]
    price: int | None = Field(default=None, gt=0, le=1000000000, strict=True)
    description: str | None = Field(default=None, min_length=3, max_length=2000)
    width_cm: int | None = Field(default=None, gt=0, le=10000, strict=True)
    height_cm: int | None = Field(default=None, gt=0, le=10000, strict=True)
    manager_note: str | None = Field(default=None, max_length=2000)

    @model_validator(mode="after")
    def require_price(self):
        if self.decision == "approve" and self.price is None:
            raise ValueError("для подтверждения нужна стоимость")
        return self


class StatusUpdate(Input):
    status: Literal["new", "in_progress", "ready", "completed", "cancelled"]
