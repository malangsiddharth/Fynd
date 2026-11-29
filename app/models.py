from typing import List

from pydantic import BaseModel, Field


class Product(BaseModel):
    id: str
    name: str
    price_cents: int
    stock: int


class CartItem(BaseModel):
    product_id: str
    quantity: int = Field(gt=0)


class CartItemAdd(BaseModel):
    product_id: str
    quantity: int = Field(gt=0)


class CartItemUpdate(BaseModel):
    quantity: int = Field(gt=0)


class CheckoutRequest(BaseModel):
    idempotency_key: str = Field(min_length=1)
    items: List[CartItem] = Field(min_length=1)


class Order(BaseModel):
    id: str
    idempotency_key: str
    items: List[CartItem]
    total_cents: int