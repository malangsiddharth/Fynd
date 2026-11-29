from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse

from .models import (
    CartItemAdd,
    CartItemUpdate,
    CheckoutRequest,
    Product,
)
from .store import Store

app = FastAPI(title="Mini Commerce API")
store = Store()

DEFAULT_PRODUCTS = [
    Product(id="p1", name="Widget", price_cents=1000, stock=10),
    Product(id="p2", name="Gadget", price_cents=2500, stock=5),
    Product(id="p3", name="Sprocket", price_cents=700, stock=3),
]


def seed_default() -> None:
    store.seed(DEFAULT_PRODUCTS)


seed_default()


# ---------- products ----------
@app.get("/products")
def list_products():
    return store.list_products()


@app.get("/products/{product_id}")
def get_product(product_id: str):
    p = store.get_product(product_id)
    if not p:
        raise HTTPException(404, "product not found")
    return p


# ---------- cart ----------
@app.get("/cart")
def get_cart():
    return store.get_cart()


@app.post("/cart/items", status_code=201)
def add_cart_item(body: CartItemAdd):
    cart, err = store.add_to_cart(body.product_id, body.quantity)
    if err:
        raise HTTPException(400, err)
    return cart


@app.patch("/cart/items/{product_id}")
def update_cart_item(product_id: str, body: CartItemUpdate):
    cart, err = store.update_cart_item(product_id, body.quantity)
    if err:
        raise HTTPException(400, err)
    return cart


@app.delete("/cart/items/{product_id}")
def delete_cart_item(product_id: str):
    return store.remove_cart_item(product_id)


# ---------- orders ----------
@app.get("/orders")
def list_orders():
    return store.list_orders()


@app.get("/orders/{order_id}")
def get_order(order_id: str):
    o = store.get_order(order_id)
    if not o:
        raise HTTPException(404, "order not found")
    return o


# ---------- checkout ----------
@app.post("/checkout")
def checkout(req: CheckoutRequest):
    outcome, result = store.checkout(req.idempotency_key, req.items)
    if outcome == "created":
        return JSONResponse(result.model_dump(), status_code=201)
    if outcome == "replay":
        return JSONResponse(result.model_dump(), status_code=200)
    if outcome == "conflict":
        raise HTTPException(
            status_code=409,
            detail={"code": "idempotency_conflict", "message": result},
        )
    if outcome == "insufficient":
        raise HTTPException(
            status_code=409,
            detail={"code": "insufficient_stock", "message": result},
        )
    if outcome == "invalid":
        raise HTTPException(
            status_code=400,
            detail={"code": "invalid_request", "message": result},
        )
    raise HTTPException(500, "unexpected outcome")