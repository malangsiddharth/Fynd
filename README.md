# Mini Commerce API — SDET submission

**Track:** SDET · **Use case:** SDET 1 — Checkout Reliability and Release Readiness

A minimal FastAPI checkout service, plus a pytest suite that proves the two
release-blocking risks in the brief:

1. A failed checkout **must not** deduct stock without creating an order.
2. A retry after a timeout **must not** create a duplicate order.

In-memory storage. No auth, no payments, no frontend, no deployment — as scoped.

---

## Requirements

- **Python 3.11–3.14.** On Python 3.14 you need **`pydantic>=2.13`** so
  `pydantic-core` installs from a prebuilt wheel. Older pydantic versions
  pin PyO3 < 0.25, which cannot compile against the 3.14 ABI and fail with
  `pydantic-core ... Building wheel ... did not run successfully`.
- No external services or databases.

## Setup — Windows PowerShell

```powershell
git clone https://github.com/malangsiddharth/Fynd.git
cd Fynd
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

## Setup — Linux / macOS / Git Bash

```bash
git clone https://github.com/malangsiddharth/Fynd.git
cd Fynd
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```

## Run the test suite — single command

```bash
pytest -v
```

Expected: **16 passed** (15 in `tests/test_checkout.py`, 1 live-TCP smoke test
in `tests/test_live_server.py`).

If your environment blocks subprocesses (some CI sandboxes do), skip the live
smoke test:

```powershell
$env:SKIP_LIVE=1; pytest -v      # 15 passed, 1 skipped
```

```bash
SKIP_LIVE=1 pytest -v            # 15 passed, 1 skipped
```

## Reproduce the regression evidence

### Windows PowerShell (no Git Bash needed)

```powershell
powershell -ExecutionPolicy Bypass -File scripts/run_regression_demo.ps1
```

### Git Bash / Linux / macOS

```bash
bash scripts/run_regression_demo.sh
```

Either produces the same three files:

- `evidence/passing_run.txt` — correct build: **16 passed**
- `evidence/regression_run.txt` — buggy build: **1 failed, 15 passed**
- `evidence/restored_run.txt` — restored build: **16 passed**

The one failing test is `tests/test_checkout.py::test_multi_item_partial_short_no_changes`.
It fails on a **stock equality assertion**, not on the HTTP status — which is
why "checking the HTTP response alone is not enough" is satisfied.

## Optional: run the API for manual exploration

```powershell
uvicorn app.main:app --reload
```

Swagger UI: `http://127.0.0.1:8000/docs`

---

## API surface

| Method | Path | Purpose |
|---|---|---|
| `GET`    | `/products`                 | List products + stock |
| `GET`    | `/products/{id}`            | Single product |
| `GET`    | `/cart`                     | View cart |
| `POST`   | `/cart/items`               | Add / accumulate cart line |
| `PATCH`  | `/cart/items/{product_id}`  | Set quantity on existing line |
| `DELETE` | `/cart/items/{product_id}`  | Remove line |
| `GET`    | `/orders`                   | List orders |
| `GET`    | `/orders/{order_id}`        | Retrieve one order |
| `POST`   | `/checkout`                 | Checkout — idempotent, all-or-nothing |

`POST /checkout` returns:

| Status | Meaning |
|---|---|
| **201** | Created — order body |
| **200** | Idempotent replay — original order body, same `id` |
| **409** | `insufficient_stock` or `idempotency_conflict` |
| **400** | `invalid_request` (unknown product) |
| **422** | Pydantic validation (non-positive / non-integer quantity, empty items) |

---

## Test matrix — one row per requirement in the brief

| Test | Brief requirement proven |
|---|---|
| `test_list_products` | Catalogue + stock visible |
| `test_successful_multi_item_checkout` | Success path; stock deducted exactly once; order retrievable by id |
| `test_invalid_quantity_rejected[0,-1,-5]` | Positive whole-number quantities only |
| `test_non_integer_quantity_rejected` | Whole numbers only (rejects `1.5`) |
| `test_checkout_at_exact_stock_limit` | Boundary at `stock == qty` |
| `test_checkout_above_stock_rejected` | Above-stock rejected; no stock change; no order |
| **`test_multi_item_partial_short_no_changes`** | **All-or-nothing: both stocks unchanged, zero orders** — asserts stock equality, not HTTP status |
| **`test_retry_same_key_same_payload_returns_original`** | **Replay returns original order; deducted only once; order count == 1** |
| **`test_retry_same_key_different_payload_rejected`** | **Key reuse with different payload → 409; no new order; no stock change** |
| `test_replay_after_stock_depleted_returns_original` | Idempotency is checked **before** stock validation |
| `test_unknown_product_rejected` | Unknown product does not mutate state |
| `test_empty_cart_rejected` | Input validation |
| `test_add_and_update_cart_items` | Cart endpoints; cart never touches product stock |
| `test_live_smoke_checkout_over_tcp` | Real uvicorn process; TCP-reachable; cold-start seeding works |

---

## Ship / Do-not-ship recommendation

**Recommendation: SHIP** — conditional on this release being single-node,
in-memory, and not restart-durable, which is exactly the scope the brief sets.

Rationale:
- All **16 tests pass** on the shipped build (`evidence/passing_run.txt`).
- The regression demo proves the suite **fails on a realistic defect**
  (deduction fused into the validation loop, `docs/DEFECT_REPORT.md` DEF-001)
  and **passes after restoration** (`evidence/regression_run.txt` →
  `evidence/restored_run.txt`).
- The two release-blocking risks the brief names — stock leak on failed
  checkout, duplicate order on retry — are asserted via **stock equality and
  order count**, not just HTTP status codes.

**This recommendation would flip to DO NOT SHIP if any of the following became
in scope for this release:**

| Gap | Flips to DO NOT SHIP when… |
|---|---|
| Concurrency / over-sell | The service handles concurrent checkouts against the same product on a multi-node deployment |
| Persistence across restart | The service can restart mid-checkout and a client may retry after restart |
| Client-side timeout retry | The client SDK's own retry-on-timeout path is in scope (server contract is proven; client is not) |

Detail below.

---

## Coverage gaps — and how each affects the ship decision

### 1. Concurrency / over-sell
The store uses an `RLock`, so serialized access is correct, but **no test
fires parallel checkouts against the same product**. A race that over-sells
would not be caught.

**Ship impact:** acceptable for a single-node, in-memory, low-traffic release
(as the brief scopes). **Blocking** for multi-tenant production. First test to
add: N threads vs stock M, assert `successes * qty <= M`.

### 2. Client-side timeout-then-retry
Idempotency is exercised by calling `POST /checkout` twice with the same key.
The real "HTTP timeout on the wire → client SDK retries" path is not simulated.

**Ship impact:** low. The *server* contract (replay returns original order;
different payload → 409) is proven by two tests plus the deplete-then-replay
test. The gap is client-side and out of the server's control.

### 3. Persistence across restart
Idempotency is stored in an in-memory dict. A restart loses it, so a client
retry after restart would create a second order.

**Ship impact:** **blocking** if the deployment can restart mid-checkout.
Out of scope per the brief ("In-memory storage is fine").

### 4. Transport realism
15 tests drive the app via FastAPI's `TestClient` (ASGI transport — full
routing, Pydantic validation, exception handlers, response serialization; no
TCP socket). `tests/test_live_server.py` boots a real `uvicorn` subprocess and
hits it over `127.0.0.1` to prove cold-start and TCP reachability.

**Ship impact:** none for this submission — the live smoke closes the
transport gap. Network-*failure* behaviour (dropped connections, real
timeouts) remains untested and is out of scope.

### 5. Cart ↔ checkout coupling
Cart endpoints exist for API completeness; `POST /checkout` takes its own
`items` payload and is not fed by the cart.

**Ship impact:** none — the brief lists cart endpoints as separate capabilities,
not as checkout inputs.

---

## Assumptions

- Client-supplied `idempotency_key`, globally unique per logical order.
- Prices are static seed data; no tax, currency, or discounts.
- Single-node, in-memory deployment.
- Seed catalogue: `p1` Widget (stock 10), `p2` Gadget (stock 5), `p3` Sprocket (stock 3).

## Data & safety

- Only synthetic seed data. No credentials, personal data, or proprietary code.
- No external network calls during tests.
- The live smoke test binds to `127.0.0.1` on an ephemeral port and tears
  down its uvicorn subprocess after the test.

## External libraries

FastAPI, Pydantic, Uvicorn, pytest, httpx — all open source, pinned in
`requirements.txt`.
