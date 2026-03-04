from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from analysis_core.public_release import build_public_release, check_public_release


def _write_minimal_sources(root: Path) -> None:
    with pd.ExcelWriter(root / "frequency_tables_current.xlsx", engine="xlsxwriter") as writer:
        pd.DataFrame({"metric": ["x"], "value": [1]}).to_excel(writer, sheet_name="summary_stats", index=False)

    with pd.ExcelWriter(root / "Question Task Demographic Data - Summary Tables.xlsx", engine="xlsxwriter") as writer:
        pd.DataFrame(
            {
                "variable": ["Age_years_from_Age", "İsim ve soyisminiz"],
                "category": ["[n/a]", "Ali Veli"],
                "n": [20, 1],
            }
        ).to_excel(writer, sheet_name="cat_all", index=False)

    (root / "v1_reliability_report.md").write_text("# Reliability\n\nDisagreement Rows 1 / Total Rows 10 (10.00%)\n", encoding="utf-8")
    synthetic_dir = root / "data_public" / "synthetic"
    synthetic_dir.mkdir(parents=True, exist_ok=True)
    (synthetic_dir / "demo.csv").write_text("id,value\n1,2\n", encoding="utf-8")


def test_build_and_check_public_release_manifest_contract(tmp_path: Path) -> None:
    _write_minimal_sources(tmp_path)
    build_result = build_public_release(tmp_path)
    assert build_result.manifest_path.exists()
    assert build_result.qa_report_path.exists()
    assert build_result.checksums_path.exists()

    manifest = json.loads(build_result.manifest_path.read_text(encoding="utf-8"))
    required = {"release_version", "created_at_utc", "assumptions", "policy", "source_records", "artifacts"}
    assert required.issubset(set(manifest))
    assert int(len(manifest["artifacts"])) >= 3

    check_result = check_public_release(tmp_path)
    assert check_result.violations == []
