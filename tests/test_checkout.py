import pytest


# ---------------------------------------------------------------------------
# Helpers — every read goes back through the API, never the Store
# ---------------------------------------------------------------------------
def _stocks(client):
    return {p["id"]: p["stock"] for p in client.get("/products").json()}


def _order_count(client):
    return len(client.get("/orders").json())


def _checkout(client, key, items):
    return client.post(
        "/checkout",
        json={"idempotency_key": key, "items": items},
    )


# ---------------------------------------------------------------------------
# Catalogue
# ---------------------------------------------------------------------------
def test_list_products(client):
    r = client.get("/products")
    assert r.status_code == 200
    products = {p["id"]: p for p in r.json()}
    assert {"p1", "p2", "p3"}.issubset(products)
    assert products["p1"]["stock"] == 10


# ---------------------------------------------------------------------------
# Happy path
# ---------------------------------------------------------------------------
def test_successful_multi_item_checkout(client):
    r = _checkout(
        client,
        "k-happy",
        [
            {"product_id": "p1", "quantity": 2},
            {"product_id": "p2", "quantity": 1},
        ],
    )
    assert r.status_code == 201
    order = r.json()
    assert order["total_cents"] == 2 * 1000 + 1 * 2500
    assert {i["product_id"] for i in order["items"]} == {"p1", "p2"}

    stocks = _stocks(client)
    assert stocks["p1"] == 8
    assert stocks["p2"] == 4
    assert stocks["p3"] == 3

    r2 = client.get(f"/orders/{order['id']}")
    assert r2.status_code == 200
    assert r2.json()["id"] == order["id"]


# ---------------------------------------------------------------------------
# Invalid quantities
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("qty", [0, -1, -5])
def test_invalid_quantity_rejected(client, qty):
    before = _stocks(client)
    r = _checkout(client, f"k-bad-{qty}", [{"product_id": "p1", "quantity": qty}])
    assert r.status_code == 422
    assert _stocks(client) == before
    assert _order_count(client) == 0


def test_non_integer_quantity_rejected(client):
    before = _stocks(client)
    r = _checkout(client, "k-float", [{"product_id": "p1", "quantity": 1.5}])
    assert r.status_code == 422
    assert _stocks(client) == before
    assert _order_count(client) == 0


# ---------------------------------------------------------------------------
# Stock boundary
# ---------------------------------------------------------------------------
def test_checkout_at_exact_stock_limit(client):
    r = _checkout(client, "k-exact", [{"product_id": "p2", "quantity": 5}])
    assert r.status_code == 201
    assert _stocks(client)["p2"] == 0


def test_checkout_above_stock_rejected(client):
    before = _stocks(client)
    r = _checkout(client, "k-over", [{"product_id": "p2", "quantity": 6}])
    assert r.status_code == 409
    assert r.json()["detail"]["code"] == "insufficient_stock"
    assert _stocks(client) == before
    assert _order_count(client) == 0


# ---------------------------------------------------------------------------
# Partial shortfall — the regression catcher
# ---------------------------------------------------------------------------
def test_multi_item_partial_short_no_changes(client):
    """
    p1 has 10, requested 2 — enough.
    p3 has 3, requested 4 — short.
    Nothing must change: neither stock nor order count.
    """
    before = _stocks(client)
    r = _checkout(
        client,
        "k-partial",
        [
            {"product_id": "p1", "quantity": 2},
            {"product_id": "p3", "quantity": 4},
        ],
    )
    assert r.status_code == 409

    after = _stocks(client)
    assert after == before, f"stock mutated: {before} -> {after}"
    assert after["p1"] == 10
    assert after["p3"] == 3
    assert _order_count(client) == 0


# ---------------------------------------------------------------------------
# Idempotency
# ---------------------------------------------------------------------------
def test_retry_same_key_same_payload_returns_original(client):
    payload = {
        "idempotency_key": "k-replay",
        "items": [{"product_id": "p1", "quantity": 2}],
    }
    r1 = client.post("/checkout", json=payload)
    assert r1.status_code == 201
    order1 = r1.json()

    r2 = client.post("/checkout", json=payload)
    assert r2.status_code == 200
    assert r2.json()["id"] == order1["id"]

    assert _stocks(client)["p1"] == 8
    assert _order_count(client) == 1


def test_retry_same_key_different_payload_rejected(client):
    r1 = client.post(
        "/checkout",
        json={
            "idempotency_key": "k-diff",
            "items": [{"product_id": "p1", "quantity": 2}],
        },
    )
    assert r1.status_code == 201
    order1 = r1.json()

    r2 = client.post(
        "/checkout",
        json={
            "idempotency_key": "k-diff",
            "items": [{"product_id": "p1", "quantity": 3}],
        },
    )
    assert r2.status_code == 409
    assert r2.json()["detail"]["code"] == "idempotency_conflict"

    assert _stocks(client)["p1"] == 8
    orders = client.get("/orders").json()
    assert len(orders) == 1
    assert orders[0]["id"] == order1["id"]


def test_replay_after_stock_depleted_returns_original(client):
    """Proves idempotency is checked BEFORE stock validation."""
    payload = {
        "idempotency_key": "k-deplete",
        "items": [{"product_id": "p3", "quantity": 3}],
    }
    r1 = client.post("/checkout", json=payload)
    assert r1.status_code == 201
    assert _stocks(client)["p3"] == 0

    r2 = client.post("/checkout", json=payload)
    assert r2.status_code == 200
    assert r2.json()["id"] == r1.json()["id"]
    assert _stocks(client)["p3"] == 0
    assert _order_count(client) == 1


# ---------------------------------------------------------------------------
# Misc rejection paths
# ---------------------------------------------------------------------------
def test_unknown_product_rejected(client):
    before = _stocks(client)
    r = _checkout(
        client, "k-unknown", [{"product_id": "does-not-exist", "quantity": 1}]
    )
    assert r.status_code == 400
    assert r.json()["detail"]["code"] == "invalid_request"
    assert _stocks(client) == before
    assert _order_count(client) == 0


def test_empty_cart_rejected(client):
    r = _checkout(client, "k-empty", [])
    assert r.status_code == 422
    assert _order_count(client) == 0


# ---------------------------------------------------------------------------
# Cart
# ---------------------------------------------------------------------------
def test_add_and_update_cart_items(client):
    r = client.post("/cart/items", json={"product_id": "p1", "quantity": 2})
    assert r.status_code == 201
    assert client.get("/cart").json() == [{"product_id": "p1", "quantity": 2}]

    r = client.patch("/cart/items/p1", json={"quantity": 4})
    assert r.status_code == 200
    assert client.get("/cart").json() == [{"product_id": "p1", "quantity": 4}]

    client.post("/cart/items", json={"product_id": "p1", "quantity": 3})
    assert client.get("/cart").json() == [{"product_id": "p1", "quantity": 7}]

    assert _stocks(client)["p1"] == 10  # cart ops never touch stock