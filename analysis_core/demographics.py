from __future__ import annotations

from dataclasses import dataclass
import math
import warnings
import re
import unicodedata
from typing import Iterable

import numpy as np
import pandas as pd
from scipy import stats

from .config import DemographicSummaryConfig
from .schemas import DemographicInputRow, validate_rows_with_model


@dataclass(frozen=True)
class DemographicSummaryRun:
    numeric_tables: dict[str, pd.DataFrame]
    categorical_tables: dict[str, pd.DataFrame]
    categorical_clean_tables: dict[str, pd.DataFrame]
    clean_column_audits: dict[str, pd.DataFrame]
    summary_info: pd.DataFrame
    schema_validation_failures: dict[str, list[dict[str, object]]]


def ascii_fold(text: str) -> str:
    normalized = unicodedata.normalize("NFKD", str(text))
    return "".join(ch for ch in normalized if not unicodedata.combining(ch)).lower()


def natural_key(text: str) -> list[int | str]:
    return [int(part) if part.isdigit() else part.lower() for part in re.split(r"(\d+)", str(text))]


def is_aggregate_column(name: str) -> bool:
    return name.endswith("_sum") or name.endswith("_avg")


def is_item_question_column(name: str, prefixes: Iterable[str]) -> bool:
    for prefix in prefixes:
        if re.match(rf"^{re.escape(prefix)}\d+(?:_|$)", name):
            return True
    return False


def variable_group_rank(name: str, prefixes: Iterable[str]) -> int:
    if is_item_question_column(name, prefixes):
        return 2
    if is_aggregate_column(name):
        return 1
    return 0


def variable_sort_token(name: str) -> str:
    token_parts: list[str] = []
    for part in natural_key(name):
        if isinstance(part, int):
            token_parts.append(f"{part:08d}")
        else:
            token_parts.append(part)
    return "|".join(token_parts)


def parse_age_years_months(value: object) -> float:
    if pd.isna(value):
        return math.nan
    text = str(value).strip()
    if not text:
        return math.nan
    match = re.match(r"^(\d+)\s*;\s*(\d+)$", text)
    if match:
        years = int(match.group(1))
        months = int(match.group(2))
        return years + months / 12.0
    try:
        return float(text.replace(",", "."))
    except ValueError:
        return math.nan


def years_float_to_years_months(value: object) -> str:
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return ""
    try:
        value_float = float(str(value).replace(",", "."))
    except (TypeError, ValueError):
        return ""
    sign = "-" if value_float < 0 else ""
    total_months = int(round(abs(value_float) * 12))
    years = total_months // 12
    months = total_months % 12
    return f"{sign}{years};{months}"


def min_max_string(min_value: float, max_value: float) -> str:
    if pd.isna(min_value) or pd.isna(max_value):
        return ""
    return f"{min_value:.3f}-{max_value:.3f}"


def numeric_descriptive_row(series: pd.Series) -> dict[str, object]:
    clean = pd.to_numeric(series, errors="coerce").dropna()
    n_total = int(len(series))
    n = int(len(clean))
    missing = int(n_total - n)

    if n == 0:
        return {
            "count": 0,
            "missing": missing,
            "missing_pct": 100.0 if n_total else 0.0,
            "mean": np.nan,
            "std": np.nan,
            "min": np.nan,
            "25%": np.nan,
            "50%": np.nan,
            "75%": np.nan,
            "max": np.nan,
            "iqr": np.nan,
            "range": np.nan,
            "min_max": "",
            "skewness": np.nan,
            "kurtosis": np.nan,
            "sem": np.nan,
            "mad": np.nan,
            "cv_pct": np.nan,
            "shapiro_W": np.nan,
            "shapiro_p": np.nan,
            "dagostino_k2": np.nan,
            "dagostino_p": np.nan,
            "jarque_bera_stat": np.nan,
            "jarque_bera_p": np.nan,
            "normality_hint": "insufficient_data",
        }

    q25 = float(clean.quantile(0.25))
    q50 = float(clean.quantile(0.50))
    q75 = float(clean.quantile(0.75))
    min_v = float(clean.min())
    max_v = float(clean.max())
    mean_v = float(clean.mean())
    std_v = float(clean.std(ddof=1)) if n > 1 else np.nan

    unique_n = int(clean.nunique(dropna=True))
    is_constant = unique_n <= 1

    shapiro_W, shapiro_p = (np.nan, np.nan)
    dag_k2, dag_p = (np.nan, np.nan)
    jb_stat, jb_p = (np.nan, np.nan)

    if not is_constant:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", category=RuntimeWarning)
            warnings.simplefilter("ignore", category=UserWarning)

            if 3 <= n <= 5000:
                shapiro_W, shapiro_p = stats.shapiro(clean)
            if n >= 8:
                dag_k2, dag_p = stats.normaltest(clean)
            if n >= 2:
                jb_stat, jb_p = stats.jarque_bera(clean)

    available_ps = [p for p in [shapiro_p, dag_p, jb_p] if not pd.isna(p)]
    if is_constant:
        hint = "constant"
    elif not available_ps:
        hint = "insufficient_data"
    else:
        hint = "approx_normal" if all(p > 0.05 for p in available_ps) else "non_normal"

    return {
        "count": n,
        "missing": missing,
        "missing_pct": (missing / n_total * 100.0) if n_total else 0.0,
        "mean": mean_v,
        "std": std_v,
        "min": min_v,
        "25%": q25,
        "50%": q50,
        "75%": q75,
        "max": max_v,
        "iqr": q75 - q25,
        "range": max_v - min_v,
        "min_max": min_max_string(min_v, max_v),
        "skewness": float(clean.skew()) if (n > 2 and not is_constant) else np.nan,
        "kurtosis": float(clean.kurt()) if (n > 3 and not is_constant) else np.nan,
        "sem": float(stats.sem(clean, nan_policy="omit")) if n > 1 else np.nan,
        "mad": float(stats.median_abs_deviation(clean, nan_policy="omit")) if n > 0 else np.nan,
        "cv_pct": float(std_v / mean_v * 100.0) if (n > 1 and mean_v != 0 and not pd.isna(std_v)) else np.nan,
        "shapiro_W": shapiro_W,
        "shapiro_p": shapiro_p,
        "dagostino_k2": dag_k2,
        "dagostino_p": dag_p,
        "jarque_bera_stat": jb_stat,
        "jarque_bera_p": jb_p,
        "normality_hint": hint,
    }


def build_numeric_summary(df: pd.DataFrame, config: DemographicSummaryConfig) -> pd.DataFrame:
    working = df.copy()
    if config.age_text_column in working.columns:
        working[config.age_years_column] = working[config.age_text_column].map(parse_age_years_months)

    numeric_columns = [col for col in working.columns if pd.api.types.is_numeric_dtype(working[col])]

    rows: list[dict[str, object]] = []
    for col in numeric_columns:
        stats_row = numeric_descriptive_row(working[col])
        stats_row["variable"] = col

        if col == config.age_years_column:
            for stat_name in ["mean", "std", "min", "25%", "50%", "75%", "max", "iqr", "range"]:
                stats_row[f"{stat_name}_ym"] = years_float_to_years_months(stats_row.get(stat_name))
        else:
            for stat_name in ["mean", "std", "min", "25%", "50%", "75%", "max", "iqr", "range"]:
                stats_row[f"{stat_name}_ym"] = ""

        rows.append(stats_row)

    summary = pd.DataFrame(rows)
    summary["_group_rank"] = summary["variable"].map(lambda name: variable_group_rank(str(name), config.item_prefixes))
    summary["_sort_token"] = summary["variable"].map(lambda name: variable_sort_token(str(name)))
    summary = (
        summary.sort_values(by=["_group_rank", "_sort_token"], ascending=[True, True])
        .drop(columns=["_group_rank", "_sort_token"])
        .reset_index(drop=True)
    )

    ordered_columns = [
        "variable",
        "count",
        "missing",
        "missing_pct",
        "mean",
        "std",
        "min",
        "25%",
        "50%",
        "75%",
        "max",
        "iqr",
        "range",
        "min_max",
        "mean_ym",
        "std_ym",
        "min_ym",
        "25%_ym",
        "50%_ym",
        "75%_ym",
        "max_ym",
        "iqr_ym",
        "range_ym",
        "sem",
        "mad",
        "cv_pct",
        "skewness",
        "kurtosis",
        "shapiro_W",
        "shapiro_p",
        "dagostino_k2",
        "dagostino_p",
        "jarque_bera_stat",
        "jarque_bera_p",
        "normality_hint",
    ]
    return summary[ordered_columns]


def categorical_columns(df: pd.DataFrame, include_columns: Iterable[str] | None = None) -> list[str]:
    if include_columns is not None:
        return [col for col in include_columns if col in df.columns]

    out: list[str] = []
    for col in df.columns:
        if pd.api.types.is_numeric_dtype(df[col]):
            continue
        out.append(col)
    return out


def prepare_categorical_series(series: pd.Series) -> pd.Series:
    cleaned = series.astype("string").str.strip()
    return cleaned.replace({"": pd.NA, "nan": pd.NA, "None": pd.NA})


def select_clean_categorical_columns(df: pd.DataFrame, config: DemographicSummaryConfig) -> tuple[list[str], pd.DataFrame]:
    selected: list[str] = []
    audit_rows: list[dict[str, object]] = []

    for col in categorical_columns(df):
        cleaned = prepare_categorical_series(df[col])
        non_missing = cleaned.dropna()

        n_total = int(len(cleaned))
        n_non_missing = int(non_missing.shape[0])
        unique_n = int(non_missing.nunique()) if n_non_missing else 0
        unique_ratio = (unique_n / n_non_missing) if n_non_missing else 0.0
        avg_len = float(non_missing.str.len().mean()) if n_non_missing else 0.0

        folded_name = ascii_fold(col)
        has_excluded_token = any(token in folded_name for token in config.clean_exclude_name_tokens)
        high_cardinality = unique_n > config.clean_max_unique_count and unique_ratio > config.clean_max_unique_ratio
        free_text_like = avg_len > config.clean_max_avg_text_length and unique_ratio > 0.35

        keep = not (has_excluded_token or high_cardinality or free_text_like)
        if keep:
            selected.append(col)

        audit_rows.append(
            {
                "variable": col,
                "keep_for_clean_view": keep,
                "excluded_reason": (
                    "name_token"
                    if has_excluded_token
                    else "high_cardinality"
                    if high_cardinality
                    else "free_text_like"
                    if free_text_like
                    else "included"
                ),
                "n_total": n_total,
                "n_non_missing": n_non_missing,
                "unique_n": unique_n,
                "unique_ratio": unique_ratio,
                "avg_text_length": avg_len,
            }
        )

    audit = pd.DataFrame(audit_rows).sort_values(by=["keep_for_clean_view", "variable"], ascending=[False, True]).reset_index(drop=True)
    return selected, audit


def build_categorical_breakdown(
    df: pd.DataFrame,
    config: DemographicSummaryConfig,
    include_columns: Iterable[str] | None = None,
) -> pd.DataFrame:
    rows: list[dict[str, object]] = []

    for col in categorical_columns(df, include_columns=include_columns):
        cleaned = prepare_categorical_series(df[col])
        n_total = int(len(cleaned))
        n_non_missing = int(cleaned.notna().sum())
        n_missing = int(cleaned.isna().sum())

        value_counts = cleaned.dropna().value_counts(dropna=False)
        for category, count in value_counts.items():
            count_int = int(count)
            rows.append(
                {
                    "variable": col,
                    "category": str(category),
                    "n": count_int,
                    "pct_non_missing": (count_int / n_non_missing * 100.0) if n_non_missing else np.nan,
                    "pct_total": (count_int / n_total * 100.0) if n_total else np.nan,
                    "n_total": n_total,
                    "n_non_missing": n_non_missing,
                    "n_missing": n_missing,
                }
            )

        if n_missing > 0:
            rows.append(
                {
                    "variable": col,
                    "category": "[missing]",
                    "n": n_missing,
                    "pct_non_missing": np.nan,
                    "pct_total": (n_missing / n_total * 100.0) if n_total else np.nan,
                    "n_total": n_total,
                    "n_non_missing": n_non_missing,
                    "n_missing": n_missing,
                }
            )

    out = pd.DataFrame(rows)
    if out.empty:
        return out

    out["_group_rank"] = out["variable"].map(lambda name: variable_group_rank(str(name), config.item_prefixes))
    out["_sort_token"] = out["variable"].map(lambda name: variable_sort_token(str(name)))
    out = (
        out.sort_values(
            by=["_group_rank", "_sort_token", "n", "category"],
            ascending=[True, True, False, True],
        )
        .drop(columns=["_group_rank", "_sort_token"])
        .reset_index(drop=True)
    )
    return out


def run_demographic_summary(config: DemographicSummaryConfig) -> DemographicSummaryRun:
    wb = pd.ExcelFile(config.input_xlsx)
    sheets = [sheet for sheet in config.sheets_to_process if sheet in wb.sheet_names]
    if not sheets:
        raise ValueError(f"None of configured sheets found. Available: {wb.sheet_names}")

    numeric_tables: dict[str, pd.DataFrame] = {}
    categorical_tables: dict[str, pd.DataFrame] = {}
    categorical_clean_tables: dict[str, pd.DataFrame] = {}
    clean_column_audits: dict[str, pd.DataFrame] = {}
    schema_validation_failures: dict[str, list[dict[str, object]]] = {}

    for sheet in sheets:
        df = wb.parse(sheet)
        schema_validation_failures[sheet] = validate_rows_with_model(
            df,
            DemographicInputRow,
            strict=config.schema_strict,
            max_errors=config.schema_max_errors,
        )
        numeric_tables[sheet] = build_numeric_summary(df, config)
        categorical_tables[sheet] = build_categorical_breakdown(df, config)
        clean_columns, clean_audit = select_clean_categorical_columns(df, config)
        categorical_clean_tables[sheet] = build_categorical_breakdown(df, config, include_columns=clean_columns)
        clean_column_audits[sheet] = clean_audit

    sheet_name_map: dict[str, dict[str, str]] = {
        "all participants": {
            "numeric": "num_all",
            "categorical": "cat_all",
            "clean_categorical": "cat_clean_all",
            "clean_rules": "cat_clean_rules_all",
        },
        "participants with demographic i": {
            "numeric": "num_demog_subset",
            "categorical": "cat_demog_subset",
            "clean_categorical": "cat_clean_demog",
            "clean_rules": "cat_clean_rules_demog",
        },
    }

    info_rows: list[dict[str, object]] = []
    with pd.ExcelWriter(config.output_xlsx, engine="xlsxwriter") as writer:
        for sheet in sheets:
            names = sheet_name_map[sheet]
            numeric_tables[sheet].to_excel(writer, sheet_name=names["numeric"], index=False)
            categorical_tables[sheet].to_excel(writer, sheet_name=names["categorical"], index=False)
            categorical_clean_tables[sheet].to_excel(writer, sheet_name=names["clean_categorical"], index=False)
            clean_column_audits[sheet].to_excel(writer, sheet_name=names["clean_rules"], index=False)

            info_rows.append(
                {
                    "source_sheet": sheet,
                    "numeric_sheet": names["numeric"],
                    "categorical_sheet": names["categorical"],
                    "clean_categorical_sheet": names["clean_categorical"],
                    "clean_rules_sheet": names["clean_rules"],
                    "numeric_variables": len(numeric_tables[sheet]),
                    "categorical_rows": len(categorical_tables[sheet]),
                    "clean_categorical_rows": len(categorical_clean_tables[sheet]),
                    "clean_categorical_variables": (
                        int(categorical_clean_tables[sheet]["variable"].nunique())
                        if not categorical_clean_tables[sheet].empty
                        else 0
                    ),
                }
            )
        summary_info = pd.DataFrame(info_rows)
        summary_info.to_excel(writer, sheet_name="summary_info", index=False)

    return DemographicSummaryRun(
        numeric_tables=numeric_tables,
        categorical_tables=categorical_tables,
        categorical_clean_tables=categorical_clean_tables,
        clean_column_audits=clean_column_audits,
        summary_info=pd.DataFrame(info_rows),
        schema_validation_failures=schema_validation_failures,
    )
