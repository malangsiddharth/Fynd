import threading
from typing import Dict, List, Optional, Tuple

from .models import CartItem, Order, Product


class Store:
    """In-memory store. All mutating ops hold a single RLock."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self.products: Dict[str, Product] = {}
        self.orders: Dict[str, Order] = {}
        self.idempotency: Dict[str, Tuple[tuple, str]] = {}
        self.cart: Dict[str, int] = {}
        self._order_seq = 0

    def seed(self, products: List[Product]) -> None:
        with self._lock:
            self.products = {p.id: p.model_copy(deep=True) for p in products}
            self.orders.clear()
            self.idempotency.clear()
            self.cart.clear()
            self._order_seq = 0

    def list_products(self) -> List[Product]:
        with self._lock:
            return [p.model_copy() for p in self.products.values()]

    def get_product(self, pid: str) -> Optional[Product]:
        with self._lock:
            p = self.products.get(pid)
            return p.model_copy() if p else None

    def get_cart(self) -> List[CartItem]:
        with self._lock:
            return [CartItem(product_id=k, quantity=v) for k, v in self.cart.items()]

    def add_to_cart(self, pid: str, quantity: int):
        with self._lock:
            if pid not in self.products:
                return None, f"unknown product {pid}"
            self.cart[pid] = self.cart.get(pid, 0) + quantity
            return self.get_cart(), None

    def update_cart_item(self, pid: str, quantity: int):
        with self._lock:
            if pid not in self.products:
                return None, f"unknown product {pid}"
            if pid not in self.cart:
                return None, f"{pid} not in cart"
            self.cart[pid] = quantity
            return self.get_cart(), None

    def remove_cart_item(self, pid: str):
        with self._lock:
            self.cart.pop(pid, None)
            return self.get_cart()

    def get_order(self, order_id: str) -> Optional[Order]:
        with self._lock:
            o = self.orders.get(order_id)
            return o.model_copy() if o else None

    def list_orders(self) -> List[Order]:
        with self._lock:
            return [o.model_copy() for o in self.orders.values()]

    def checkout(self, idempotency_key: str, items: List[CartItem]):
        with self._lock:
            agg: Dict[str, int] = {}
            for i in items:
                agg[i.product_id] = agg.get(i.product_id, 0) + i.quantity
            fp = tuple(sorted(agg.items()))

            # 1) Idempotency FIRST — a replay after stock was consumed still succeeds
            if idempotency_key in self.idempotency:
                stored_fp, order_id = self.idempotency[idempotency_key]
                if stored_fp == fp:
                    return "replay", self.orders[order_id].model_copy()
                return "conflict", "idempotency key reused with a different payload"

            # 2) Validate EVERY item before touching anything
            for pid, qty in agg.items():
                prod = self.products.get(pid)
                if prod is None:
                    return "invalid", f"unknown product {pid}"
                if prod.stock < qty:
                    return "insufficient", f"{pid}: have {prod.stock}, need {qty}"

            # 3) Deduct all — safe now that everything validated
            total = 0
            for pid, qty in agg.items():
                prod = self.products[pid]
                prod.stock -= qty
                total += prod.price_cents * qty

            # 4) Create exactly one order
            self._order_seq += 1
            order = Order(
                id=f"ord-{self._order_seq}",
                idempotency_key=idempotency_key,
                items=[CartItem(product_id=pid, quantity=qty) for pid, qty in agg.items()],
                total_cents=total,
            )
            self.orders[order.id] = order
            self.idempotency[idempotency_key] = (fp, order.id)
            return "created", order.model_copy()