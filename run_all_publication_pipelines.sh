#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RUN_INDEX_PATH="${ROOT_DIR}/workflow_library/runs/run_index.csv"

NOTEBOOKS=(
  "demographic_scale_aggregation.ipynb"
  "frequency_analysis_clean.ipynb"
  "frequency_with_demographics.ipynb"
  "v1_reliability_check.ipynb"
  "demographics_descriptive_summary.ipynb"
)

echo "Project root: ${ROOT_DIR}"
echo "Executing publication notebooks..."

for nb in "${NOTEBOOKS[@]}"; do
  nb_path="${ROOT_DIR}/${nb}"
  if [[ ! -f "${nb_path}" ]]; then
    echo "Missing notebook: ${nb_path}" >&2
    exit 1
  fi
  echo ""
  echo "==> Running ${nb}"
  jupyter nbconvert --to notebook --execute --inplace "${nb_path}"
done

echo ""
if [[ ! -f "${RUN_INDEX_PATH}" ]]; then
  echo "Run index not found: ${RUN_INDEX_PATH}" >&2
  exit 1
fi

echo "Latest run IDs by workflow:"
python - "${RUN_INDEX_PATH}" <<'PY'
from __future__ import annotations

import csv
from pathlib import Path
import sys

run_index_path = Path(sys.argv[1])
required_workflows = [
    "demographic-scale-aggregation",
    "frequency-analysis",
    "frequency-with-demographics",
    "reliability-v1",
    "demographics-summary",
]

rows: list[dict[str, str]] = []
with run_index_path.open("r", encoding="utf-8", newline="") as handle:
    reader = csv.DictReader(handle)
    rows = list(reader)

if not rows:
    print("  (no runs found)")
    raise SystemExit(0)

for workflow_slug in required_workflows:
    matches = [r for r in rows if r.get("workflow_slug") == workflow_slug]
    if not matches:
        print(f"  {workflow_slug}: (no run found)")
        continue
    latest = sorted(matches, key=lambda r: r.get("created_at_utc", ""))[-1]
    run_id = latest.get("run_id", "")
    created_at = latest.get("created_at_utc", "")
    print(f"  {workflow_slug}: {run_id} ({created_at})")
PY

echo ""
echo "All publication pipelines completed."
