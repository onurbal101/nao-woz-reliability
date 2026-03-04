from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re
from typing import Sequence

import pandas as pd
from sklearn.metrics import cohen_kappa_score

from .config import ReliabilityConfig
from .io import load_coder_dataframe
from .normalize import normalize_nullable_text, standardize_if_fact
from .schemas import ReliabilityInputRow, validate_rows_with_model
from .stats import wilson_ci


@dataclass(frozen=True)
class ReliabilityRun:
    busra_raw: pd.DataFrame
    zeynep_raw: pd.DataFrame
    busra_filtered: pd.DataFrame
    zeynep_filtered: pd.DataFrame
    diagnostics: pd.DataFrame
    paired: pd.DataFrame
    coded_columns: list[str]
    metrics: pd.DataFrame
    category_tables: dict[str, pd.DataFrame]
    disagreements: pd.DataFrame
    grouped_disagreement_tables: dict[str, pd.DataFrame]
    summary_table: pd.DataFrame
    category_table: pd.DataFrame
    disagreement_summary_line: str
    schema_validation_failures_busra: list[dict[str, object]]
    schema_validation_failures_zeynep: list[dict[str, object]]
    category_drift_busra: pd.DataFrame
    category_drift_zeynep: pd.DataFrame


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
    out_rows: list[dict[str, object]] = []
    for column, allowed in checks.items():
        if column not in df.columns:
            continue
        values = normalize_nullable_text(df[column]).str.lower()
        invalid = values.notna() & ~values.isin(allowed)
        for row_idx, value in values[invalid].items():
            out_rows.append(
                {
                    "row_index": int(row_idx),
                    "column": column,
                    "value": str(value),
                    "reason": "category_drift",
                }
            )
    return pd.DataFrame(out_rows)


def standardize_annotations(df: pd.DataFrame) -> pd.DataFrame:
    standardized = df.copy()

    for col in ["condition", "item", "linguistic_type", "question_type", "question_target", "question_content", "level", "if_fact"]:
        if col in standardized.columns:
            standardized[col] = normalize_nullable_text(standardized[col]).str.lower()

    if "linguistic_type" in standardized.columns:
        standardized["linguistic_type"] = standardized["linguistic_type"].fillna("statement")

    required = {"question_target", "question_content", "level"}
    if required.issubset(standardized.columns):
        targets_without_content = {"robot-related", "non-information", "other"}
        mask = standardized["question_target"].isin(targets_without_content)
        standardized.loc[mask, ["question_content", "level"]] = pd.NA
        standardized["question_target"] = standardized["question_target"].replace({"other": "non-information"})

    if "if_fact" in standardized.columns:
        standardized["if_fact"] = standardize_if_fact(standardized["if_fact"])

    return standardized


def filter_rows(df: pd.DataFrame, config: ReliabilityConfig) -> pd.DataFrame:
    mask = df["condition"].isin(config.accepted_conditions) & df["Speaker"].eq(config.speaker)

    if config.require_non_empty_item:
        item_values = df["item"].fillna("").astype(str).str.strip()
        mask &= item_values.ne("")

    return df.loc[mask].copy()


def duplicate_key_count(df: pd.DataFrame, key_columns: Sequence[str]) -> int:
    return int(df.duplicated(list(key_columns), keep=False).sum())


def build_pairing_diagnostics(
    busra_df: pd.DataFrame,
    zeynep_df: pd.DataFrame,
    key_columns: Sequence[str],
) -> pd.DataFrame:
    busra_keys = busra_df[list(key_columns)].drop_duplicates()
    zeynep_keys = zeynep_df[list(key_columns)].drop_duplicates()

    coverage = busra_keys.merge(
        zeynep_keys,
        on=list(key_columns),
        how="outer",
        indicator=True,
    )["_merge"].value_counts()

    rows = [
        {"metric": "busra_rows_filtered", "value": int(len(busra_df))},
        {"metric": "zeynep_rows_filtered", "value": int(len(zeynep_df))},
        {"metric": "shared_keys", "value": int(coverage.get("both", 0))},
        {"metric": "busra_only_keys", "value": int(coverage.get("left_only", 0))},
        {"metric": "zeynep_only_keys", "value": int(coverage.get("right_only", 0))},
        {"metric": "busra_duplicate_key_rows", "value": duplicate_key_count(busra_df, key_columns)},
        {"metric": "zeynep_duplicate_key_rows", "value": duplicate_key_count(zeynep_df, key_columns)},
    ]
    return pd.DataFrame(rows)


def pair_annotations(
    busra_df: pd.DataFrame,
    zeynep_df: pd.DataFrame,
    config: ReliabilityConfig,
    validate: str = "one_to_one",
) -> pd.DataFrame:
    return busra_df.merge(
        zeynep_df,
        on=list(config.key_columns),
        how="inner",
        suffixes=("_busra", "_zeynep"),
        validate=validate,
    )


def existing_coded_columns(paired_df: pd.DataFrame, expected_columns: Sequence[str]) -> list[str]:
    return [
        column
        for column in expected_columns
        if f"{column}_busra" in paired_df.columns and f"{column}_zeynep" in paired_df.columns
    ]


def aligned_labels(
    paired_df: pd.DataFrame,
    column: str,
    drop_na: bool = True,
) -> tuple[pd.Series, pd.Series]:
    left = paired_df[f"{column}_busra"]
    right = paired_df[f"{column}_zeynep"]

    if drop_na:
        valid = left.notna() & right.notna()
        left = left.loc[valid]
        right = right.loc[valid]

    return left.astype("string"), right.astype("string")


def safe_kappa(left: pd.Series, right: pd.Series) -> float:
    if left.empty:
        return float("nan")

    unique_count = pd.concat([left, right], ignore_index=True).nunique(dropna=False)
    if unique_count <= 1:
        return float("nan")

    return float(cohen_kappa_score(left, right))


def compute_reliability_metrics(
    paired_df: pd.DataFrame,
    coded_columns: Sequence[str],
    drop_na: bool = True,
) -> pd.DataFrame:
    rows: list[dict[str, float | int | str]] = []

    for column in coded_columns:
        left_raw = paired_df[f"{column}_busra"]
        right_raw = paired_df[f"{column}_zeynep"]

        both_present = left_raw.notna() & right_raw.notna()
        either_present = left_raw.notna() | right_raw.notna()
        one_missing = left_raw.isna() ^ right_raw.isna()
        both_missing = left_raw.isna() & right_raw.isna()

        left, right = aligned_labels(paired_df, column, drop_na=drop_na)
        n_pairs = int(len(left))
        n_agree = int(left.eq(right).sum())
        agreement = float((n_agree / n_pairs) * 100.0) if n_pairs else float("nan")
        ci_low, ci_high = wilson_ci(n_agree, n_pairs) if n_pairs else (float("nan"), float("nan"))
        rows.append(
            {
                "column": column,
                "n_pairs": n_pairs,
                "n_agree": n_agree,
                "agreement_pct": agreement,
                "agreement_ci_low_pct": (ci_low * 100.0 if pd.notna(ci_low) else float("nan")),
                "agreement_ci_high_pct": (ci_high * 100.0 if pd.notna(ci_high) else float("nan")),
                "kappa": safe_kappa(left, right),
                "n_one_missing": int(one_missing.sum()),
                "n_both_missing": int(both_missing.sum()),
                "n_either_present": int(either_present.sum()),
                "n_both_present": int(both_present.sum()),
            }
        )

    return pd.DataFrame(rows)


def compute_category_agreement(
    paired_df: pd.DataFrame,
    column: str,
    drop_na: bool = True,
) -> pd.DataFrame:
    left, right = aligned_labels(paired_df, column, drop_na=drop_na)

    if left.empty:
        return pd.DataFrame(columns=["column", "value", "n_either", "n_both", "overlap_agreement_pct"])

    values = sorted(set(left.unique()).union(set(right.unique())))
    rows: list[dict[str, float | int | str]] = []

    for value in values:
        left_has_value = left.eq(value)
        right_has_value = right.eq(value)
        either_has_value = left_has_value | right_has_value

        n_either = int(either_has_value.sum())
        n_both = int((left_has_value & right_has_value).sum())
        overlap_pct = float((n_both / n_either) * 100) if n_either else float("nan")

        rows.append(
            {
                "column": column,
                "value": value,
                "n_either": n_either,
                "n_both": n_both,
                "overlap_agreement_pct": overlap_pct,
            }
        )

    return pd.DataFrame(rows).sort_values(
        by=["overlap_agreement_pct", "n_either"],
        ascending=[True, False],
    ).reset_index(drop=True)


def disagreement_columns_for_each_row(
    paired_df: pd.DataFrame,
    coded_columns: Sequence[str],
) -> pd.Series:
    mismatches = {
        column: paired_df[f"{column}_busra"].astype("string").fillna("<NA>").ne(
            paired_df[f"{column}_zeynep"].astype("string").fillna("<NA>")
        )
        for column in coded_columns
    }
    mismatch_df = pd.DataFrame(mismatches)
    return mismatch_df.apply(
        lambda row: [column for column, is_mismatch in row.items() if bool(is_mismatch)],
        axis=1,
    )


def extract_disagreements(
    paired_df: pd.DataFrame,
    coded_columns: Sequence[str],
    metadata_columns: Sequence[str],
) -> pd.DataFrame:
    mismatch_columns = disagreement_columns_for_each_row(paired_df, coded_columns)
    has_disagreement = mismatch_columns.map(len).gt(0)

    disagreements = paired_df.loc[has_disagreement, list(metadata_columns)].copy()
    disagreements["disagreement_columns"] = mismatch_columns.loc[has_disagreement].map(", ".join)

    for column in coded_columns:
        col_busra = f"{column}_busra"
        col_zeynep = f"{column}_zeynep"
        disagreements[col_busra] = paired_df.loc[has_disagreement, col_busra]
        disagreements[col_zeynep] = paired_df.loc[has_disagreement, col_zeynep]

    return disagreements.reset_index(drop=True)


def comparable_text(value: object) -> str:
    if pd.isna(value):
        return ""
    return str(value).strip()


def merged_text_for_export(row: pd.Series) -> str:
    text_busra = comparable_text(row.get("Text_busra", ""))
    text_zeynep = comparable_text(row.get("Text_zeynep", ""))

    if text_busra == text_zeynep:
        return text_busra
    if not text_busra:
        return text_zeynep
    if not text_zeynep:
        return text_busra
    return f"BUSRA: {text_busra} || ZEYNEP: {text_zeynep}"


def build_grouped_disagreement_tables(
    paired_df: pd.DataFrame,
    coded_columns: Sequence[str],
) -> dict[str, pd.DataFrame]:
    grouped_rows: dict[tuple[str, ...], list[dict[str, object]]] = {}

    for _, row in paired_df.iterrows():
        diff_columns: list[str] = []

        for column in coded_columns:
            value_busra = comparable_text(row.get(f"{column}_busra"))
            value_zeynep = comparable_text(row.get(f"{column}_zeynep"))
            if value_busra != value_zeynep:
                diff_columns.append(column)

        if not diff_columns:
            continue

        group_key = tuple(sorted(diff_columns))
        row_entry: dict[str, object] = {
            "id_raw_busra": row.get("id_raw_busra", pd.NA),
            "id_raw_zeynep": row.get("id_raw_zeynep", pd.NA),
            "Line ID": row.get("Line ID", pd.NA),
            "Start Time": row.get("Start Time", pd.NA),
            "End Time": row.get("End Time", pd.NA),
            "Speaker": row.get("Speaker", pd.NA),
            "Text": merged_text_for_export(row),
            "item_busra": row.get("item_busra", pd.NA),
            "item_zeynep": row.get("item_zeynep", pd.NA),
        }

        dynamic_columns = [column for column in sorted(diff_columns) if column != "item"]
        for column in dynamic_columns:
            row_entry[f"{column}_busra"] = row.get(f"{column}_busra", pd.NA)
            row_entry[f"{column}_zeynep"] = row.get(f"{column}_zeynep", pd.NA)

        grouped_rows.setdefault(group_key, []).append(row_entry)

    return {
        ", ".join(columns): pd.DataFrame(rows)
        for columns, rows in grouped_rows.items()
    }


def make_excel_sheet_name(raw_name: str, used_names: set[str]) -> str:
    cleaned = re.sub(r"[\[\]\*\?/\\:]", "", raw_name.replace(", ", " ").strip())
    base_name = (cleaned or "group")[:31]

    if base_name not in used_names:
        used_names.add(base_name)
        return base_name

    suffix_index = 2
    while True:
        suffix = f"_{suffix_index}"
        candidate = base_name[: 31 - len(suffix)] + suffix
        if candidate not in used_names:
            used_names.add(candidate)
            return candidate
        suffix_index += 1


def write_grouped_disagreements_excel_like_original(
    grouped_tables: dict[str, pd.DataFrame],
    output_file: Path,
) -> None:
    with pd.ExcelWriter(output_file, engine="xlsxwriter") as writer:
        if not grouped_tables:
            return

        used_sheet_names: set[str] = set()
        for group_name, group_df in grouped_tables.items():
            sheet_name = make_excel_sheet_name(group_name, used_sheet_names)
            group_df.to_excel(writer, sheet_name=sheet_name, index=False)
            worksheet = writer.sheets[sheet_name]
            for col_idx, col_name in enumerate(group_df.columns):
                width = max(len(str(col_name)), 15)
                if "Text" in str(col_name):
                    width = 50
                worksheet.set_column(col_idx, col_idx, width)


def category_label(value: object) -> str:
    if pd.isna(value):
        return "[blank]"
    text = str(value).strip()
    return text if text else "[blank]"


def sort_categories(values: Sequence[str]) -> list[str]:
    return sorted(values, key=lambda value: (value != "[blank]", value.lower()))


def category_counts_for_column(paired_df: pd.DataFrame, column: str) -> pd.Series:
    left = paired_df[f"{column}_busra"].map(category_label)
    right = paired_df[f"{column}_zeynep"].map(category_label)
    combined = pd.concat([left, right], ignore_index=True)

    counts = combined.value_counts(dropna=False)
    ordered_categories = sort_categories([str(item) for item in counts.index.tolist()])
    return counts.reindex(ordered_categories, fill_value=0)


def category_items_text(counts: pd.Series) -> str:
    return ", ".join(f"{category} (n={int(count)})" for category, count in counts.items())


def build_markdown_summary(
    metrics_df: pd.DataFrame,
    paired_df: pd.DataFrame,
    coded_columns: Sequence[str],
) -> pd.DataFrame:
    metric_lookup = metrics_df.set_index("column")
    rows: list[dict[str, float | int | str]] = []

    for column in coded_columns:
        if column not in metric_lookup.index:
            continue

        metric_row = metric_lookup.loc[column]
        mismatch_mask = paired_df[f"{column}_busra"].astype("string").fillna("[blank]").ne(
            paired_df[f"{column}_zeynep"].astype("string").fillna("[blank]")
        )
        disagreement_n = int(mismatch_mask.sum())
        disagreement_pct = (disagreement_n / len(paired_df) * 100.0) if len(paired_df) else float("nan")

        counts = category_counts_for_column(paired_df, column)
        rows.append(
            {
                "Column": column,
                "N Pairs": int(metric_row["n_pairs"]),
                "Agreement Pct": float(metric_row["agreement_pct"]) if pd.notna(metric_row["agreement_pct"]) else float("nan"),
                "Agreement CI Low": float(metric_row["agreement_ci_low_pct"]) if pd.notna(metric_row["agreement_ci_low_pct"]) else float("nan"),
                "Agreement CI High": float(metric_row["agreement_ci_high_pct"]) if pd.notna(metric_row["agreement_ci_high_pct"]) else float("nan"),
                "Kappa": float(metric_row["kappa"]) if pd.notna(metric_row["kappa"]) else float("nan"),
                "Dropped One-Sided Missing": int(metric_row["n_one_missing"]) if "n_one_missing" in metric_row else 0,
                "Both Missing": int(metric_row["n_both_missing"]) if "n_both_missing" in metric_row else 0,
                "Disagreement N": disagreement_n,
                "Disagreement Pct": disagreement_pct,
                "Category Items": category_items_text(counts),
            }
        )

    return pd.DataFrame(rows).sort_values("Column").reset_index(drop=True)


def build_markdown_category_table(paired_df: pd.DataFrame, coded_columns: Sequence[str]) -> pd.DataFrame:
    rows: list[dict[str, str]] = []

    for column in sorted(coded_columns):
        counts = category_counts_for_column(paired_df, column)
        rows.append(
            {
                "Column": column,
                "Categories": ", ".join(counts.index.tolist()),
                "Category Counts": category_items_text(counts),
            }
        )

    return pd.DataFrame(rows)


def markdown_escape(text: object) -> str:
    return str(text).replace("|", "\\|")


def to_markdown_table(df: pd.DataFrame) -> str:
    if df.empty:
        return "| (no rows) |\n|---|"

    safe_df = df.fillna("").copy()
    for col in safe_df.columns:
        safe_df[col] = safe_df[col].map(markdown_escape)

    headers = list(safe_df.columns)
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join(["---"] * len(headers)) + " |",
    ]

    for row in safe_df.itertuples(index=False, name=None):
        lines.append("| " + " | ".join(map(str, row)) + " |")

    return "\n".join(lines)


def format_summary_for_markdown(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out["Agreement Pct"] = out["Agreement Pct"].map(lambda value: f"{value:.2f}%" if pd.notna(value) else "nan")
    out["Agreement CI Low"] = out["Agreement CI Low"].map(lambda value: f"{value:.2f}%" if pd.notna(value) else "nan")
    out["Agreement CI High"] = out["Agreement CI High"].map(lambda value: f"{value:.2f}%" if pd.notna(value) else "nan")
    out["Kappa"] = out["Kappa"].map(lambda value: f"{value:.3f}" if pd.notna(value) else "nan")
    out["Disagreement Pct"] = out["Disagreement Pct"].map(lambda value: f"{value:.2f}%" if pd.notna(value) else "nan")
    return out


def write_markdown_report(
    metrics: pd.DataFrame,
    paired: pd.DataFrame,
    coded_columns: Sequence[str],
    disagreements: pd.DataFrame,
    output_path: Path,
) -> tuple[pd.DataFrame, pd.DataFrame, str]:
    summary_table = build_markdown_summary(metrics, paired, coded_columns)
    category_table = build_markdown_category_table(paired, coded_columns)
    summary_markdown = format_summary_for_markdown(summary_table)

    disagreement_count = int(len(disagreements))
    total_count = int(len(paired))
    disagreement_pct = (disagreement_count / total_count * 100.0) if total_count else float("nan")
    disagreement_summary_line = (
        f"Disagreement Rows {disagreement_count} / Total Rows {total_count} "
        f"({disagreement_pct:.2f}%)"
    )

    report_lines = [
        "# V1 Reliability Report",
        "",
        disagreement_summary_line,
        "",
        "## Column Summary",
        to_markdown_table(summary_markdown),
        "",
        "## Category Options by Column",
        to_markdown_table(category_table),
        "",
    ]
    output_path.write_text("\n".join(report_lines), encoding="utf-8")
    return summary_table, category_table, disagreement_summary_line


def print_legacy_reliability_text(
    metrics_df: pd.DataFrame,
    category_tables_map: dict[str, pd.DataFrame],
    coded_columns: Sequence[str],
) -> None:
    metric_lookup = metrics_df.set_index("column")
    for column in coded_columns:
        if column not in metric_lookup.index:
            continue

        metric_row = metric_lookup.loc[column]
        agreement = metric_row["agreement_pct"]
        kappa = metric_row["kappa"]

        print(f"Percentage Agreement for {column}: {agreement:.2f}%" if pd.notna(agreement) else f"Percentage Agreement for {column}: nan")
        print(f"Cohen's Kappa for {column}: {kappa:.2f}" if pd.notna(kappa) else f"Cohen's Kappa for {column}: nan")
        print("-" * 40)
        print(f"Category-wise Agreement for {column}:")
        category_df = category_tables_map.get(column, pd.DataFrame())
        if category_df.empty:
            print("  No category rows available")
        else:
            for row in category_df.itertuples(index=False):
                value = row.value
                agreement_pct = row.overlap_agreement_pct
                if pd.notna(agreement_pct):
                    print(f"  Agreement for '{value}': {agreement_pct:.2f}%")
                else:
                    print(f"  No occurrences of '{value}'")
        print("-" * 40)


def run_reliability_pipeline(config: ReliabilityConfig) -> ReliabilityRun:
    busra_raw = load_coder_dataframe(config.busra_dir, coder_label="busra")
    zeynep_raw = load_coder_dataframe(config.zeynep_dir, coder_label="zeynep")
    busra_schema_failures = validate_rows_with_model(
        busra_raw,
        ReliabilityInputRow,
        strict=config.schema_strict,
        max_errors=config.schema_max_errors,
    )
    zeynep_schema_failures = validate_rows_with_model(
        zeynep_raw,
        ReliabilityInputRow,
        strict=config.schema_strict,
        max_errors=config.schema_max_errors,
    )

    busra_filtered = filter_rows(standardize_annotations(busra_raw), config)
    zeynep_filtered = filter_rows(standardize_annotations(zeynep_raw), config)
    busra_drift = detect_category_drift(
        busra_filtered,
        allowed_linguistic_type=config.allowed_linguistic_type,
        allowed_question_target=config.allowed_question_target,
        allowed_if_fact=config.allowed_if_fact,
    )
    zeynep_drift = detect_category_drift(
        zeynep_filtered,
        allowed_linguistic_type=config.allowed_linguistic_type,
        allowed_question_target=config.allowed_question_target,
        allowed_if_fact=config.allowed_if_fact,
    )
    if config.reject_category_drift and (not busra_drift.empty or not zeynep_drift.empty):
        sample = pd.concat([busra_drift.assign(coder="busra"), zeynep_drift.assign(coder="zeynep")], ignore_index=True)
        raise ValueError(f"Category drift detected in reliability input. Examples: {sample.head(5).to_dict(orient='records')}")

    diagnostics = build_pairing_diagnostics(busra_filtered, zeynep_filtered, config.key_columns)

    if duplicate_key_count(busra_filtered, config.key_columns) > 0 or duplicate_key_count(zeynep_filtered, config.key_columns) > 0:
        raise ValueError("Key columns are not unique. Resolve duplicate keys before computing reliability.")

    paired = pair_annotations(busra_filtered, zeynep_filtered, config, validate="one_to_one")
    coded_columns = existing_coded_columns(paired, config.coded_columns)
    metrics = compute_reliability_metrics(paired, coded_columns, drop_na=True)
    category_tables = {
        column: compute_category_agreement(paired, column, drop_na=True)
        for column in coded_columns
    }

    preferred_metadata_columns = [
        "id_raw_busra",
        "id_raw_zeynep",
        "Line ID",
        "Start Time",
        "End Time",
        "Speaker",
        "Text_busra",
        "Text_zeynep",
        "item_busra",
        "item_zeynep",
    ]
    metadata_columns = [column for column in preferred_metadata_columns if column in paired.columns]
    disagreements = extract_disagreements(paired, coded_columns, metadata_columns)
    grouped_disagreement_tables = build_grouped_disagreement_tables(paired, coded_columns)

    write_grouped_disagreements_excel_like_original(grouped_disagreement_tables, config.grouped_disagreements_xlsx)
    summary_table, category_table, disagreement_summary_line = write_markdown_report(
        metrics,
        paired,
        coded_columns,
        disagreements,
        output_path=config.report_markdown,
    )

    return ReliabilityRun(
        busra_raw=busra_raw,
        zeynep_raw=zeynep_raw,
        busra_filtered=busra_filtered,
        zeynep_filtered=zeynep_filtered,
        diagnostics=diagnostics,
        paired=paired,
        coded_columns=coded_columns,
        metrics=metrics,
        category_tables=category_tables,
        disagreements=disagreements,
        grouped_disagreement_tables=grouped_disagreement_tables,
        summary_table=summary_table,
        category_table=category_table,
        disagreement_summary_line=disagreement_summary_line,
        schema_validation_failures_busra=busra_schema_failures,
        schema_validation_failures_zeynep=zeynep_schema_failures,
        category_drift_busra=busra_drift,
        category_drift_zeynep=zeynep_drift,
    )
