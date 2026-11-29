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
