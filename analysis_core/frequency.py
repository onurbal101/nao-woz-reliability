from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence
import re

import pandas as pd

from .config import FrequencyConfig
from .io import discover_excel_groups, keep_preferred_overlap_source, load_selected_data, select_groups, summarize_session_overlap
from .normalize import normalize_nullable_text, standardize_if_fact
from .schemas import FrequencyInputRow, validate_rows_with_model
from .stats import wilson_ci


TEXT_COLUMNS: tuple[str, ...] = (
    "Speaker",
    "Text",
    "condition",
    "item",
    "linguistic_type",
    "question_type",
    "question_target",
    "question_content",
    "level",
)


@dataclass(frozen=True)
class FrequencyRun:
    raw_loaded_df: pd.DataFrame
    raw_df: pd.DataFrame
    df_clean: pd.DataFrame
    df_filtered: pd.DataFrame
    df_if_fact: pd.DataFrame
    load_errors: pd.DataFrame
    overlap_before: dict[str, list[str] | int]
    overlap_after: dict[str, list[str] | int]
    filter_diagnostics: pd.DataFrame
    count_tables: dict[str, pd.DataFrame]
    percent_tables: dict[str, pd.DataFrame]
    count_percent_tables: dict[str, pd.DataFrame]
    count_tables_if_fact: dict[str, pd.DataFrame]
    percent_tables_if_fact: dict[str, pd.DataFrame]
    count_percent_tables_if_fact: dict[str, pd.DataFrame]
    summary_stats: pd.DataFrame
    schema_validation_failures_raw: list[dict[str, object]]
    schema_validation_failures_clean: list[dict[str, object]]
    category_drift: pd.DataFrame


def detect_category_drift(
    df: pd.DataFrame,
    *,
    allowed_linguistic_type: Sequence[str],
    allowed_question_target: Sequence[str],
    allowed_if_fact: Sequence[str],
) -> pd.DataFrame:
    checks = {
        "linguistic_type": {v.lower() for v in allowed_linguistic_type},
        "question_target": {v.lower() for v in allowed_question_target},
        "if_fact": {v.lower() for v in allowed_if_fact},
    }

    drift_rows: list[dict[str, object]] = []
    for column, allowed in checks.items():
        if column not in df.columns:
            continue
        values = normalize_nullable_text(df[column]).str.lower()
        invalid = values.notna() & ~values.isin(allowed)
        for row_idx, value in values[invalid].items():
            drift_rows.append(
                {
                    "row_index": int(row_idx),
                    "column": column,
                    "value": str(value),
                    "reason": "category_drift",
                }
            )
    return pd.DataFrame(drift_rows)


def count_sentences(text: object) -> int:
    if pd.isna(text):
        return 1

    value = str(text).strip()
    if not value:
        return 1

    ending_count = len(re.findall(r"[.!?]+", value))
    if ending_count == 0:
        return 1
    return ending_count if value[-1] in ".!?" else ending_count + 1


def split_multiselect(series: pd.Series) -> pd.Series:
    return series.astype("string").str.split(",")


def clean_count_values(series: pd.Series) -> pd.Series:
    return normalize_nullable_text(series)


def clean_annotations(df: pd.DataFrame) -> pd.DataFrame:
    cleaned = df.copy()

    for column in TEXT_COLUMNS:
        if column in cleaned.columns:
            cleaned[column] = normalize_nullable_text(cleaned[column])

    cleaned["condition"] = cleaned["condition"].str.lower()
    cleaned["linguistic_type"] = cleaned["linguistic_type"].str.lower()
    cleaned["question_target"] = cleaned["question_target"].str.lower()

    cleaned["linguistic_type"] = cleaned["linguistic_type"].fillna("statement")
    cleaned["question_target"] = cleaned["question_target"].replace({"other": "non-information"})
    cleaned["if_fact"] = standardize_if_fact(cleaned["if_fact"])

    clear_content = cleaned["question_target"].isin(["robot-related", "non-information"])
    cleaned.loc[clear_content, ["question_content", "level"]] = pd.NA

    return cleaned


def apply_filters(
    df: pd.DataFrame,
    include_conditions: Sequence[str],
    speaker: str | None,
    exclude_items: Sequence[str] | None,
    drop_question_without_target: bool,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    filtered = df.copy()
    log_rows: list[dict[str, object]] = [{"step": "input", "rows": len(filtered)}]

    include_set = {condition.lower() for condition in include_conditions}
    if include_set:
        filtered = filtered[filtered["condition"].isin(include_set)]
    log_rows.append({"step": "condition_filter", "rows": len(filtered)})

    if speaker:
        filtered = filtered[filtered["Speaker"].str.upper() == speaker.upper()]
    log_rows.append({"step": "speaker_filter", "rows": len(filtered)})

    filtered = filtered[filtered["item"].notna()]
    log_rows.append({"step": "non_empty_item", "rows": len(filtered)})

    exclude_set = set(exclude_items or ())
    if exclude_set:
        filtered = filtered[~filtered["item"].isin(exclude_set)]
    log_rows.append({"step": "exclude_items", "rows": len(filtered)})

    if drop_question_without_target:
        missing_target = (filtered["linguistic_type"] == "question") & filtered["question_target"].isna()
        filtered = filtered[~missing_target]
    log_rows.append({"step": "drop_question_without_target", "rows": len(filtered)})

    return filtered, pd.DataFrame(log_rows)


def compute_frequency_table(
    df: pd.DataFrame,
    groupby: Sequence[str],
    columns: Sequence[str],
    split_columns: Sequence[str],
) -> pd.DataFrame:
    split_set = set(split_columns)
    result_parts: list[pd.DataFrame] = []

    line_totals = df.groupby(list(groupby), dropna=False).size().to_frame(name="total")
    line_totals.columns = pd.MultiIndex.from_tuples([("lines", "total")])
    result_parts.append(line_totals)

    sentence_totals = (
        df.groupby(list(groupby), dropna=False)["Text"]
        .apply(lambda values: values.map(count_sentences).sum())
        .to_frame(name="total")
    )
    sentence_totals.columns = pd.MultiIndex.from_tuples([("sentences", "total")])
    result_parts.append(sentence_totals)

    for column in columns:
        if column not in df.columns:
            continue

        working = df[list(groupby) + [column]].copy()
        if column in split_set:
            working[column] = split_multiselect(working[column])
            working = working.explode(column)

        working[column] = clean_count_values(working[column])
        working = working.dropna(subset=[column])

        freq_df = (
            working.groupby(list(groupby) + [column], dropna=False)
            .size()
            .unstack(fill_value=0)
        )
        freq_df.columns = pd.MultiIndex.from_product([[column], freq_df.columns])
        result_parts.append(freq_df)

    final_df = pd.concat(result_parts, axis=1).fillna(0)
    final_df = final_df.sort_index(axis=1, level=[0, 1])
    return final_df.astype("int64")


def compute_percent_table(count_df: pd.DataFrame, decimals: int = 1) -> pd.DataFrame:
    percent_parts: list[pd.DataFrame] = []

    for top_level in count_df.columns.get_level_values(0).unique():
        subset = count_df.xs(top_level, axis=1, level=0, drop_level=False)
        denominator = subset.sum(axis=1).replace(0, pd.NA)
        percent_parts.append(subset.div(denominator, axis=0) * 100)

    percent_df = pd.concat(percent_parts, axis=1)
    return percent_df.sort_index(axis=1, level=[0, 1]).round(decimals)


def compute_count_percent_table(
    count_df: pd.DataFrame,
    percent_df: pd.DataFrame,
    percent_decimals: int = 1,
) -> pd.DataFrame:
    count_text = count_df.astype("int64").astype(str)
    percent_rounded = percent_df.round(percent_decimals)
    formatter = lambda value: "" if pd.isna(value) else f"{value:.{percent_decimals}f}%"
    if hasattr(percent_rounded, "map"):
        percent_text = percent_rounded.map(formatter)
    else:
        percent_text = percent_rounded.applymap(formatter)

    combined = count_text + " (" + percent_text + ")"
    return combined.where(percent_text != "", count_text)


def _proportion_row(
    metric: str,
    category: str,
    successes: int,
    trials: int,
    denominator_definition: str,
    group: str = "overall",
) -> dict[str, object]:
    if trials <= 0:
        return {
            "metric": metric,
            "group": group,
            "category": category,
            "n": successes,
            "N": trials,
            "proportion": pd.NA,
            "ci_low": pd.NA,
            "ci_high": pd.NA,
            "denominator_definition": denominator_definition,
        }

    ci_low, ci_high = wilson_ci(successes, trials)
    return {
        "metric": metric,
        "group": group,
        "category": category,
        "n": successes,
        "N": trials,
        "proportion": successes / trials,
        "ci_low": ci_low,
        "ci_high": ci_high,
        "denominator_definition": denominator_definition,
    }


def build_summary_stats(df_filtered: pd.DataFrame, df_if_fact: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, object]] = []

    total_lines = int(len(df_filtered))
    rows.append(_proportion_row(
        metric="question_rate",
        category="question",
        successes=int(df_filtered["linguistic_type"].eq("question").sum()),
        trials=total_lines,
        denominator_definition="all filtered lines",
    ))
    rows.append(_proportion_row(
        metric="statement_rate",
        category="statement",
        successes=int(df_filtered["linguistic_type"].eq("statement").sum()),
        trials=total_lines,
        denominator_definition="all filtered lines",
    ))

    elicitable_lines = int(len(df_if_fact))
    rows.append(_proportion_row(
        metric="elicitation_rate",
        category="elicited",
        successes=int(df_if_fact["if_fact"].eq("elicited").sum()),
        trials=elicitable_lines,
        denominator_definition="filtered lines with non-missing if_fact",
    ))
    rows.append(_proportion_row(
        metric="elicitation_rate",
        category="not elicited",
        successes=int(df_if_fact["if_fact"].eq("not elicited").sum()),
        trials=elicitable_lines,
        denominator_definition="filtered lines with non-missing if_fact",
    ))

    for condition in sorted(df_if_fact["condition"].dropna().unique().tolist()):
        condition_subset = df_if_fact[df_if_fact["condition"] == condition]
        condition_trials = int(len(condition_subset))
        for category in ("elicited", "not elicited"):
            rows.append(_proportion_row(
                metric="elicitation_rate",
                category=category,
                successes=int(condition_subset["if_fact"].eq(category).sum()),
                trials=condition_trials,
                denominator_definition=f"filtered lines with non-missing if_fact in condition={condition}",
                group=f"condition={condition}",
            ))

    question_df = df_filtered[df_filtered["linguistic_type"].eq("question")].copy()
    for condition in sorted(question_df["condition"].dropna().unique().tolist()):
        subset = question_df[question_df["condition"] == condition]

        for col, metric_name in [("question_target", "target_share"), ("question_type", "type_share")]:
            counts = subset[col].dropna().value_counts().head(3)
            denominator = int(subset[col].dropna().shape[0])
            for category, n in counts.items():
                rows.append(_proportion_row(
                    metric=metric_name,
                    category=str(category),
                    successes=int(n),
                    trials=denominator,
                    denominator_definition=f"questions in condition={condition} with non-missing {col}",
                    group=f"condition={condition}",
                ))

    rows.append({
        "metric": "missingness",
        "group": "overall",
        "category": "if_fact_missing",
        "n": int(df_filtered["if_fact"].isna().sum()),
        "N": total_lines,
        "proportion": (
            float(df_filtered["if_fact"].isna().mean())
            if total_lines
            else pd.NA
        ),
        "ci_low": pd.NA,
        "ci_high": pd.NA,
        "denominator_definition": "all filtered lines",
    })
    rows.append({
        "metric": "missingness",
        "group": "overall",
        "category": "fact_id_missing",
        "n": int(df_filtered["fact_id"].isna().sum()),
        "N": total_lines,
        "proportion": (
            float(df_filtered["fact_id"].isna().mean())
            if total_lines
            else pd.NA
        ),
        "ci_low": pd.NA,
        "ci_high": pd.NA,
        "denominator_definition": "all filtered lines",
    })

    out = pd.DataFrame(rows)
    out["proportion_pct"] = out["proportion"].map(lambda v: pd.NA if pd.isna(v) else float(v) * 100.0)
    out["ci_low_pct"] = out["ci_low"].map(lambda v: pd.NA if pd.isna(v) else float(v) * 100.0)
    out["ci_high_pct"] = out["ci_high"].map(lambda v: pd.NA if pd.isna(v) else float(v) * 100.0)
    return out[
        [
            "metric",
            "group",
            "category",
            "n",
            "N",
            "proportion",
            "proportion_pct",
            "ci_low",
            "ci_high",
            "ci_low_pct",
            "ci_high_pct",
            "denominator_definition",
        ]
    ]


def _build_main_tables(
    df_filtered: pd.DataFrame,
    base_group: Sequence[str],
    config: FrequencyConfig,
) -> tuple[dict[str, pd.DataFrame], dict[str, pd.DataFrame], dict[str, pd.DataFrame]]:
    count_tables = {
        "by_session": compute_frequency_table(
            df_filtered,
            groupby=base_group,
            columns=config.columns_to_count,
            split_columns=config.multi_select_columns,
        ),
        "by_session_condition": compute_frequency_table(
            df_filtered,
            groupby=list(base_group) + ["condition"],
            columns=[column for column in config.columns_to_count if column != "condition"],
            split_columns=config.multi_select_columns,
        ),
        "by_session_condition_item": compute_frequency_table(
            df_filtered,
            groupby=list(base_group) + ["condition", "item"],
            columns=("linguistic_type", "question_type", "question_target", "question_content", "level"),
            split_columns=config.multi_select_columns,
        ),
    }

    percent_tables = {name: compute_percent_table(table) for name, table in count_tables.items()}
    count_percent_tables = {
        name: compute_count_percent_table(count_tables[name], percent_tables[name])
        for name in count_tables
    }
    return count_tables, percent_tables, count_percent_tables


def _build_if_fact_tables(
    df_if_fact: pd.DataFrame,
    base_group: Sequence[str],
    config: FrequencyConfig,
) -> tuple[dict[str, pd.DataFrame], dict[str, pd.DataFrame], dict[str, pd.DataFrame]]:
    count_tables = {
        "by_session_if_fact": compute_frequency_table(
            df_if_fact,
            groupby=list(base_group) + ["if_fact"],
            columns=config.columns_to_count,
            split_columns=config.multi_select_columns,
        ),
        "by_session_condition_if_fact": compute_frequency_table(
            df_if_fact,
            groupby=list(base_group) + ["condition", "if_fact"],
            columns=[column for column in config.columns_to_count if column != "condition"],
            split_columns=config.multi_select_columns,
        ),
        "by_session_condition_item_if_fact": compute_frequency_table(
            df_if_fact,
            groupby=list(base_group) + ["condition", "item", "if_fact"],
            columns=("linguistic_type", "question_type", "question_target", "question_content", "level"),
            split_columns=config.multi_select_columns,
        ),
    }

    percent_tables = {name: compute_percent_table(table) for name, table in count_tables.items()}
    count_percent_tables = {
        name: compute_count_percent_table(count_tables[name], percent_tables[name])
        for name in count_tables
    }
    return count_tables, percent_tables, count_percent_tables


def run_frequency_pipeline(config: FrequencyConfig) -> FrequencyRun:
    excel_groups = discover_excel_groups(config.data_root, config.ignored_output_files)
    selected_groups = select_groups(excel_groups, config.include_groups)

    raw_loaded_df, load_errors = load_selected_data(selected_groups)
    raw_schema_failures = validate_rows_with_model(
        raw_loaded_df,
        FrequencyInputRow,
        strict=config.schema_strict,
        max_errors=config.schema_max_errors,
    )
    overlap_before = summarize_session_overlap(raw_loaded_df)

    raw_df = keep_preferred_overlap_source(raw_loaded_df, config.preferred_coder_for_overlap)
    overlap_after = summarize_session_overlap(raw_df)

    df_clean = clean_annotations(raw_df)
    clean_schema_failures = validate_rows_with_model(
        df_clean,
        FrequencyInputRow,
        strict=config.schema_strict,
        max_errors=config.schema_max_errors,
    )
    category_drift = detect_category_drift(
        df_clean,
        allowed_linguistic_type=config.allowed_linguistic_type,
        allowed_question_target=config.allowed_question_target,
        allowed_if_fact=config.allowed_if_fact,
    )
    if not category_drift.empty and config.reject_category_drift:
        example = category_drift.head(5).to_dict(orient="records")
        raise ValueError(f"Category drift detected in cleaned annotations. Examples: {example}")

    df_filtered, filter_diagnostics = apply_filters(
        df_clean,
        include_conditions=config.include_conditions,
        speaker=config.speaker_filter,
        exclude_items=config.exclude_items,
        drop_question_without_target=config.drop_question_without_target,
    )
    df_if_fact = df_filtered[df_filtered["if_fact"].notna()].copy()

    session_group_counts = (
        df_filtered[["session_id", "coder_group"]]
        .drop_duplicates()
        .groupby("session_id")
        .size()
    )
    multi_source_sessions = int((session_group_counts > 1).sum())
    base_group: list[str] = ["session_id"] if multi_source_sessions == 0 else ["coder_group", "session_id"]

    count_tables, percent_tables, count_percent_tables = _build_main_tables(df_filtered, base_group, config)
    count_tables_if_fact, percent_tables_if_fact, count_percent_tables_if_fact = _build_if_fact_tables(
        df_if_fact,
        base_group,
        config,
    )
    summary_stats = build_summary_stats(df_filtered, df_if_fact)

    load_errors_df = pd.DataFrame(load_errors, columns=["path", "error"])

    return FrequencyRun(
        raw_loaded_df=raw_loaded_df,
        raw_df=raw_df,
        df_clean=df_clean,
        df_filtered=df_filtered,
        df_if_fact=df_if_fact,
        load_errors=load_errors_df,
        overlap_before=overlap_before,
        overlap_after=overlap_after,
        filter_diagnostics=filter_diagnostics,
        count_tables=count_tables,
        percent_tables=percent_tables,
        count_percent_tables=count_percent_tables,
        count_tables_if_fact=count_tables_if_fact,
        percent_tables_if_fact=percent_tables_if_fact,
        count_percent_tables_if_fact=count_percent_tables_if_fact,
        summary_stats=summary_stats,
        schema_validation_failures_raw=raw_schema_failures,
        schema_validation_failures_clean=clean_schema_failures,
        category_drift=category_drift,
    )


def build_frequency_sheet_order(run: FrequencyRun) -> list[tuple[str, pd.DataFrame]]:
    return [
        ("count_session", run.count_tables["by_session"]),
        ("count_session_condition", run.count_tables["by_session_condition"]),
        ("count_session_condition_item", run.count_tables["by_session_condition_item"]),
        ("percent_session", run.percent_tables["by_session"]),
        ("percent_session_condition", run.percent_tables["by_session_condition"]),
        ("percent_session_condition_item", run.percent_tables["by_session_condition_item"]),
        ("count_percent_session", run.count_percent_tables["by_session"]),
        ("count_percent_session_condition", run.count_percent_tables["by_session_condition"]),
        ("count_percent_sess_cond_item", run.count_percent_tables["by_session_condition_item"]),
        ("count_session_if_fact", run.count_tables_if_fact["by_session_if_fact"]),
        ("count_session_condition_if_fact", run.count_tables_if_fact["by_session_condition_if_fact"]),
        ("count_session_cond_item_if_fact", run.count_tables_if_fact["by_session_condition_item_if_fact"]),
        ("percent_session_if_fact", run.percent_tables_if_fact["by_session_if_fact"]),
        ("percent_session_condition_if_fact", run.percent_tables_if_fact["by_session_condition_if_fact"]),
        ("percent_session_cond_item_if_fact", run.percent_tables_if_fact["by_session_condition_item_if_fact"]),
        ("count_percent_session_if_fact", run.count_percent_tables_if_fact["by_session_if_fact"]),
        ("count_percent_session_condition_if_fact", run.count_percent_tables_if_fact["by_session_condition_if_fact"]),
        ("count_percent_sess_cond_item_if_fact", run.count_percent_tables_if_fact["by_session_condition_item_if_fact"]),
        ("summary_stats", run.summary_stats),
    ]
