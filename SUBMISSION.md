# Submission — requirement coverage

**Track:** SDET · **Use case:** SDET 1 — Checkout Reliability and Release Readiness
**Repo:** https://github.com/malangsiddharth/Fynd

## Brief → artifact

| Brief line | Artifact |
|---|---|
| Source code | `app/`, `tests/`, `regression/`, `scripts/` |
| README with setup + test commands | `README.md` §Setup, §Run the test suite |
| Test results — working run | `evidence/passing_run.txt` |
| Test results — regression run | `evidence/regression_run.txt` |
| Ship / do-not-ship recommendation | `README.md` §Ship / Do-not-ship recommendation |
| Coverage gaps that affect the decision | `README.md` §Coverage gaps (each gap has a **Ship impact:** line) |
| Defect report | `docs/DEFECT_REPORT.md` (DEF-001) |

## Test matrix → brief requirement

See `README.md` §Test matrix (one row per requirement in the brief).

## Reproduce

```bash
pytest -v                                              # 16 passed
bash scripts/run_regression_demo.sh                    # Linux / macOS / Git Bash
powershell -ExecutionPolicy Bypass -File scripts/run_regression_demo.ps1   # Windows
```
