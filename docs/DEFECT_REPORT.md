# Defect Report — DEF-001

**Title:** Stock deducted before validation, leaving partial mutations on a
failed multi-item checkout.

**Severity:** High
**Priority:** High
**Status:** Fixed (correct implementation shipped; buggy version retained only
as a demo fixture in `regression/store_buggy.py`)

**Component:** `app/store.py` → `Store.checkout()`
**Affected endpoint:** `POST /checkout`
**Environment:** In-memory build; pytest suite in this repository
(Python 3.14, pytest 8.3.3, FastAPI 0.115.x, Pydantic 2.13.x).

---

## Summary

The buggy implementation fuses stock validation and stock deduction into a
single loop over the aggregated checkout lines. When an early item is in
stock but a later item is short, the early item's stock is already decremented
by the time the shortfall is detected. The HTTP response is still `409
insufficient_stock` — identical to the correct behaviour — so a response-only
test does not surface the defect. State is silently corrupted.

This is exactly the "failed checkout might deduct stock without creating an
order" risk named in the brief.

---

## Reproduction

Seed catalogue used by the suite:

| Product | Price (cents) | Stock |
|---|---|---|
| `p1` Widget   | 1000 | 10 |
| `p2` Gadget   | 2500 | 5  |
| `p3` Sprocket | 700  | 3  |

Request:
