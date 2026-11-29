## Ship / Do-not-ship recommendation

**Recommendation: SHIP** — conditional on the release blast radius being
single-node, in-memory, and low-traffic, as the brief scopes.

Rationale: all 16 tests pass on the shipped build; the regression demo
(`./scripts/run_regression_demo.sh`) proves the suite fails on a realistic
defect (deduction before validation) and passes after restoration. The two
release-blocking risks the brief names — stock leak on failed checkout and
duplicate order on retry — are covered by assertions on **stock equality and
order count**, not HTTP status alone.

This recommendation **would flip to DO NOT SHIP** if any of the gaps below
were in scope for this release:
- Concurrent checkouts against the same product (over-sell risk, untested).
- Horizontal scaling / restart durability (idempotency table is in-memory).
- Client-side timeout-then-retry path (server contract is tested, client SDK is not).

See §Known gaps for detail.

## Known gaps / not tested

### 1. Concurrency / over-sell
The store uses an `RLock`, but no test fires parallel checkouts against the
same product. **Ship impact:** acceptable for single-node, low-traffic release;
blocking for multi-tenant production. First test to add: N threads vs stock M,
assert `successes * qty <= M`.

### 2. Client-side timeout retry
Idempotency is exercised by calling the endpoint twice with the same key. The
real HTTP-timeout-then-retry path from a client SDK is not simulated.
**Ship impact:** low — the server contract is proven; the gap is client-side.

### 3. Persistence across restart
In-memory only; a restart loses the idempotency table, so a post-restart
replay would double-charge. **Ship impact:** blocking if the deployment can
restart mid-checkout; out of scope per the brief.

### 4. Transport realism
15 tests drive the app via `TestClient` (ASGI transport — full routing,
Pydantic, serialization; no TCP socket). `tests/test_live_server.py` boots a
real uvicorn process to prove cold-start + TCP reachability. **Ship impact:**
none — the live smoke closes the gap; network-failure behaviour is out of scope.
