from __future__ import annotations

import re
from pathlib import Path
import nbformat
import json

import pandas as pd

from analysis_core.config import DemographicSummaryConfig, FrequencyConfig, ReliabilityConfig
from analysis_core.demographics import run_demographic_summary
from analysis_core.excel_export import write_workbook
from analysis_core.frequency import build_frequency_sheet_order, run_frequency_pipeline
from analysis_core.manifest import finalize_run_artifacts
from analysis_core.qa import assert_percent_consistency
from analysis_core.reliability import run_reliability_pipeline


ROOT = Path(__file__).resolve().parents[1]


def test_frequency_pipeline_exports_legacy_and_if_fact_sheets(tmp_path: Path) -> None:
    output_xlsx = tmp_path / "frequency_tables_current.xlsx"
    config = FrequencyConfig(
        data_root=ROOT,
        include_groups=("Busra_V1", "Zeynep_V1"),
        preferred_coder_for_overlap="busra",
        output_xlsx=output_xlsx,
    )

    run = run_frequency_pipeline(config)
    alias_map = write_workbook(output_xlsx, build_frequency_sheet_order(run))

    wb = pd.ExcelFile(output_xlsx)
    required = {
        "count_session",
        "count_session_condition",
        "count_session_condition_item",
        "percent_session",
        "percent_session_condition",
        "percent_session_condition_item",
        "count_percent_session",
        "count_percent_session_condition",
        "count_percent_sess_cond_item",
        "count_session_if_fact",
        "count_session_condition_if_fact",
        "count_session_cond_item_if_fact",
        "percent_session_if_fact",
        "percent_sess_cond_if_fact",
        "percent_sess_cond_item_if",
        "count_percent_session_if_fact",
        "count_pct_sess_cond_if_fact",
        "count_pct_sess_cond_item_if",
        "summary_stats",
    }
    assert required.issubset(set(wb.sheet_names))
    assert int(run.overlap_after["overlap_count"]) == 0
    assert run.category_drift.empty
    assert alias_map["percent_session_condition_if_fact"] == "percent_sess_cond_if_fact"

    assert_percent_consistency(run.count_tables["by_session"], run.percent_tables["by_session"])
    assert_percent_consistency(
        run.count_tables_if_fact["by_session_if_fact"],
        run.percent_tables_if_fact["by_session_if_fact"],
    )
    summary = wb.parse("summary_stats")
    assert not any(str(col).startswith("Unnamed:") for col in summary.columns)
    assert "denominator_definition" in summary.columns
    assert int((summary["category"] == "fact_id_missing").sum()) >= 1
    informative_elicitation = summary[
        (summary["metric"] == "elicitation_rate")
        & (summary["group"] == "condition=informative")
        & (summary["category"].isin(["elicited", "not elicited"]))
    ]
    assert set(informative_elicitation["category"].tolist()) == {"elicited", "not elicited"}


def test_reliability_pipeline_report_and_disagreement_export_match(tmp_path: Path) -> None:
    grouped = tmp_path / "coding_disagreements_grouped.xlsx"
    report = tmp_path / "v1_reliability_report.md"
    config = ReliabilityConfig(
        busra_dir=ROOT / "Busra_V1",
        zeynep_dir=ROOT / "Zeynep_V1",
        grouped_disagreements_xlsx=grouped,
        report_markdown=report,
    )

    run = run_reliability_pipeline(config)
    assert grouped.exists()
    assert report.exists()

    text = report.read_text(encoding="utf-8")
    m = re.search(r"Disagreement Rows\s+(\d+)\s+/\s+Total Rows\s+(\d+)\s+\(([\d.]+)%\)", text)
    assert m is not None
    assert int(m.group(1)) == len(run.disagreements)
    assert int(m.group(2)) == len(run.paired)

    wb = pd.ExcelFile(grouped)
    exported_rows = sum(len(wb.parse(sheet)) for sheet in wb.sheet_names)
    assert exported_rows == len(run.disagreements)
    assert run.category_drift_busra.empty
    assert run.category_drift_zeynep.empty


def test_demographics_summary_outputs_expected_clean_sheets(tmp_path: Path) -> None:
    output = tmp_path / "Question Task Demographic Data - Summary Tables.xlsx"
    config = DemographicSummaryConfig(
        input_xlsx=ROOT / "Question Task Demographic Data - Aggregated.xlsx",
        output_xlsx=output,
        sheets_to_process=("all participants", "participants with demographic i"),
    )
    run_demographic_summary(config)
    wb = pd.ExcelFile(output)
    expected = {
        "num_all",
        "cat_all",
        "cat_clean_all",
        "cat_clean_rules_all",
        "num_demog_subset",
        "cat_demog_subset",
        "cat_clean_demog",
        "cat_clean_rules_demog",
        "summary_info",
    }
    assert expected.issubset(set(wb.sheet_names))

    num_all = wb.parse("num_all")
    age_row = num_all[num_all["variable"] == "Age_years_from_Age"]
    assert not age_row.empty
    assert isinstance(age_row["mean_ym"].iloc[0], str)


def test_manifest_writer_creates_registry_and_hashed_artifacts(tmp_path: Path) -> None:
    artifact = tmp_path / "artifact.txt"
    artifact.write_text("hello manifest", encoding="utf-8")

    runs_root = tmp_path / "runs"
    out = finalize_run_artifacts(
        project_root=ROOT,
        workflow_slug="integration-check",
        assumptions=["test assumption"],
        filters={"speaker": "CHI"},
        denominator_policy="line-based",
        sheet_aliases={"logical": "physical"},
        artifact_paths=[artifact],
        row_counts={"rows": 1},
        dropped_row_counts={"dropped": 0},
        warnings=[],
        qa_checks={"ok": True},
        overlap_summary={"overlap_count": 0},
        percent_consistency={"count_vs_pct": True},
        missingness_summary={"if_fact_missing": 0},
        schema_validation_failures=[],
        notes=["integration test"],
        runs_root=runs_root,
    )

    assert out.manifest_path.exists()
    assert out.qa_report_path.exists()
    assert out.environment_path.exists()
    assert out.run_index_path.exists()

    copied = [p for p in out.run_dir.glob("artifact_*.txt")]
    assert len(copied) == 1

    run_index = pd.read_csv(out.run_index_path)
    assert int(len(run_index)) >= 1
    assert out.run_id in set(run_index["run_id"].astype(str))

    manifest = json.loads(out.manifest_path.read_text(encoding="utf-8"))
    records = manifest.get("artifact_records", [])
    assert len(records) == 1
    assert "sha256" in records[0]
    assert str(copied[0].name).startswith("artifact_")


def test_active_notebooks_are_wrappers_with_manifest_and_legacy_is_archived() -> None:
    active = [
        ROOT / "frequency_analysis_clean.ipynb",
        ROOT / "v1_reliability_check.ipynb",
        ROOT / "demographics_descriptive_summary.ipynb",
        ROOT / "demographic_scale_aggregation.ipynb",
        ROOT / "frequency_with_demographics.ipynb",
    ]
    for path in active:
        assert path.exists()
        nb = nbformat.read(path, as_version=4)
        code = "\n".join(cell.source for cell in nb.cells if cell.cell_type == "code")
        assert "finalize_run_artifacts" in code

    legacy = [
        ROOT / "legacy" / "frequency_analysis.ipynb",
        ROOT / "legacy" / "analysis.ipynb",
        ROOT / "legacy" / "tables.ipynb",
        ROOT / "legacy" / "wide_analysis.ipynb",
        ROOT / "legacy" / "reliability.ipynb",
    ]
    for path in legacy:
        assert path.exists()
