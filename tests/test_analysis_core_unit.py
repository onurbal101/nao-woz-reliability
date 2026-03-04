from __future__ import annotations

from datetime import datetime, timezone
import math
from pathlib import Path

import pandas as pd

from analysis_core.excel_export import resolve_sheet_aliases
from analysis_core.frequency import compute_count_percent_table, compute_percent_table, count_sentences, detect_category_drift
from analysis_core.manifest import generate_run_id
from analysis_core.io import keep_preferred_overlap_source
from analysis_core.normalize import standardize_if_fact
from analysis_core.schemas import FrequencyInputRow, RunManifestModel, validate_rows_with_model
from analysis_core.stats import wilson_ci


def test_count_sentences_edge_cases() -> None:
    assert count_sentences("Hello.") == 1
    assert count_sentences("Hello. World.") == 2
    assert count_sentences("Hello. World") == 2
    assert count_sentences("No punctuation here") == 1
    assert count_sentences("") == 1
    assert count_sentences(None) == 1


def test_overlap_preference_keeps_preferred_coder() -> None:
    df = pd.DataFrame(
        {
            "session_id": ["S1", "S1", "S2", "S3"],
            "coder_role": ["busra", "zeynep", "zeynep", "busra"],
            "x": [1, 2, 3, 4],
        }
    )
    out = keep_preferred_overlap_source(df, "busra")
    assert set(out["session_id"]) == {"S1", "S2", "S3"}
    assert int(((out["session_id"] == "S1") & (out["coder_role"] == "zeynep")).sum()) == 0


def test_if_fact_canonicalization() -> None:
    s = pd.Series(["elicited", "ElIcTeD", "not elicited", "non-elicited", "", None, "unknown"])
    out = standardize_if_fact(s)
    assert out.iloc[0] == "elicited"
    assert out.iloc[1] == "elicited"
    assert out.iloc[2] == "not elicited"
    assert out.iloc[3] == "not elicited"
    assert pd.isna(out.iloc[4])
    assert pd.isna(out.iloc[5])
    assert pd.isna(out.iloc[6])


def test_wilson_ci_bounds_and_small_n() -> None:
    lo, hi = wilson_ci(5, 10)
    assert 0.0 <= lo <= hi <= 1.0

    lo0, hi0 = wilson_ci(0, 0)
    assert math.isnan(lo0)
    assert math.isnan(hi0)


def test_percent_and_count_percent_consistency() -> None:
    idx = pd.Index(["A", "B"], name="session_id")
    cols = pd.MultiIndex.from_tuples(
        [
            ("lines", "total"),
            ("linguistic_type", "question"),
            ("linguistic_type", "statement"),
        ]
    )
    count_df = pd.DataFrame([[10, 4, 6], [8, 2, 6]], index=idx, columns=cols)

    percent_df = compute_percent_table(count_df, decimals=1)
    cp_df = compute_count_percent_table(count_df, percent_df, percent_decimals=1)
    assert cp_df.loc["A", ("linguistic_type", "question")] == "4 (40.0%)"
    assert cp_df.loc["B", ("linguistic_type", "statement")] == "6 (75.0%)"


def test_pydantic_row_validation_pass_and_fail() -> None:
    valid_df = pd.DataFrame(
        [
            {
                "Line ID": 1,
                "Speaker": "CHI",
                "Text": "Hello.",
                "condition": "informative",
                "item": "item1",
                "linguistic_type": "question",
                "question_target": "fact",
                "if_fact": "elicited",
                "session_id": "S1",
                "coder_group": "Busra_V1",
                "coder_role": "busra",
            }
        ]
    )
    assert validate_rows_with_model(valid_df, FrequencyInputRow, strict=True) == []

    invalid_df = pd.DataFrame([{"Line ID": 1, "Speaker": "", "session_id": "S1", "coder_group": "Busra_V1", "coder_role": "busra"}])
    errors = validate_rows_with_model(invalid_df, FrequencyInputRow, strict=False)
    assert len(errors) == 1


def test_sheet_alias_generation_is_deterministic_and_limited() -> None:
    names = [
        "count_percent_session_condition_if_fact",
        "count_percent_sess_cond_item_if_fact",
        "percent_session_condition_if_fact",
    ]
    alias_map_a = resolve_sheet_aliases(names)
    alias_map_b = resolve_sheet_aliases(names)
    assert alias_map_a == alias_map_b
    assert all(len(v) <= 31 for v in alias_map_a.values())
    assert alias_map_a["count_percent_session_condition_if_fact"] == "count_pct_sess_cond_if_fact"
    assert alias_map_a["percent_session_condition_if_fact"] == "percent_sess_cond_if_fact"


def test_manifest_model_round_trip_json() -> None:
    run_id = generate_run_id("frequency-analysis", "nogit", now_utc=datetime(2026, 2, 27, 12, 0, 0, tzinfo=timezone.utc))
    model = RunManifestModel(
        run_id=run_id,
        workflow_slug="frequency-analysis",
        created_at_utc=datetime(2026, 2, 27, 12, 0, 0, tzinfo=timezone.utc),
        project_root=str(Path(".").resolve()),
        git_hash="nogit",
        assumptions=["a", "b"],
        filters={"speaker": "CHI"},
        schema_version="1.0.0",
        denominator_policy="line-based",
        sheet_aliases={"logical": "physical"},
        artifact_records=[],
        row_counts={"rows": 1},
        dropped_row_counts={"dropped": 0},
        warnings=[],
        software_versions={"python": "3.12"},
    )
    payload = model.model_dump_json()
    restored = RunManifestModel.model_validate_json(payload)
    assert restored.run_id == model.run_id
    assert restored.workflow_slug == "frequency-analysis"


def test_category_drift_detection_flags_unseen_values() -> None:
    df = pd.DataFrame(
        {
            "linguistic_type": ["question", "statement", "prompt"],
            "question_target": ["fact", "label", "alien"],
            "if_fact": ["elicited", "not elicited", "maybe"],
        }
    )
    drift = detect_category_drift(
        df,
        allowed_linguistic_type=("question", "statement"),
        allowed_question_target=("fact", "label", "explanation", "robot-related", "non-information"),
        allowed_if_fact=("elicited", "not elicited"),
    )
    assert not drift.empty
    assert set(drift["column"]) == {"linguistic_type", "question_target", "if_fact"}
