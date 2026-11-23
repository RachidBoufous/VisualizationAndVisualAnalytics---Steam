
#!/usr/bin/env bash

set -euo pipefail

# Always execute from the project root, regardless
# of the directory from which this script was called.

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

cd "$PROJECT_ROOT"

echo "Project root: $PROJECT_ROOT"

# Prevent false-positive results from compileall or Ruff.
if [[ ! -f "dashboard/app.py" ]]; then
    echo "[FAIL] dashboard/app.py not found."
    echo "Check that preflight.sh is inside the project's scripts folder."
    exit 1
fi

if [[ ! -f "data/processed/dashboard_explorer_games.parquet" ]]; then
    echo "[FAIL] Explorer dataset not found."
    echo "Expected: data/processed/dashboard_explorer_games.parquet"
    exit 1
fi

echo "============================================"
echo " SteamScope 2.0 — Preflight Validation"
echo "============================================"

echo ""
echo "[1/4] Checking Python syntax..."

python -m compileall -q dashboard scripts

echo "[PASS] Python syntax"


echo ""
echo "[2/4] Checking undefined variables..."

python -m ruff check \
    dashboard scripts \
    --select F821,F822,F823

echo "[PASS] Static analysis"


echo ""
echo "[3/4] Checking dataset integrity..."

python - <<'PY'
from pathlib import Path
import pandas as pd

path = Path(
    "data/processed/dashboard_explorer_games.parquet"
)

if not path.is_file():
    raise FileNotFoundError(path)

required = [
    "appID",
    "release_year",
    "genre_list",
    "source_reviews",
    "source_positive_pct",
    "developer_list",
    "publisher_list",
]

games = pd.read_parquet(
    path,
    columns=required,
)

missing = set(required) - set(games.columns)
assert not missing, f"Missing columns: {missing}"

assert games["appID"].notna().all()
assert games["appID"].is_unique

assert len(games) == 124146, (
    f"Unexpected snapshot size: {len(games):,}"
)

years = pd.to_numeric(
    games["release_year"],
    errors="coerce",
).dropna()

assert not years.empty

print(f"Games: {len(games):,}")
print(f"Available years: {years.nunique()}")
print(f"Year range: {int(years.min())}–{int(years.max())}")
print("[PASS] Dataset integrity")
PY


echo ""
echo "[4/4] Running regression tests..."

tests=(
    "scripts/test_universe.py"
    "scripts/test_universe_trends.py"
    "scripts/test_studio_platforms.py"
    "scripts/test_drilldown.py"
    "scripts/test_genre_intelligence.py"
    "scripts/test_genre_connections.py"
    "scripts/test_genre_studios.py"
    "scripts/validate_steamscope.py"
)

for test_script in "${tests[@]}"; do
    if [[ -f "$test_script" ]]; then
        echo ""
        echo "Running $test_script..."
        python "$test_script"
        echo "[PASS] $test_script"
    else
        echo "[SKIP] $test_script not found"
    fi
done

echo ""
echo "============================================"
echo " STEAMSCOPE PREFLIGHT PASSED"
echo "============================================"
