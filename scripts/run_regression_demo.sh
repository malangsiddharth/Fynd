#!/usr/bin/env bash
# Demonstrates the suite catches a realistic defect, then restores.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p evidence
BACKUP=".store_backup.py"

echo "=== [1/3] Baseline (correct implementation) ==="
pytest -q --no-header | tee evidence/passing_run.txt

echo
echo "=== [2/3] Introducing regression (deduct during validation) ==="
cp app/store.py "$BACKUP"
cp regression/store_buggy.py app/store.py
set +e
pytest -q --no-header | tee evidence/regression_run.txt
regression_rc=${PIPESTATUS[0]}
set -e
cp "$BACKUP" app/store.py
rm -f "$BACKUP"

echo
echo "=== [3/3] Restored (rerun must pass) ==="
pytest -q --no-header | tee evidence/restored_run.txt

if [[ "${regression_rc}" -eq 0 ]]; then
  echo "ERROR: regression run did not fail — suite has a coverage gap!" >&2
  exit 1
fi
echo
echo "OK — regression caught, restored. Evidence in evidence/*.txt"