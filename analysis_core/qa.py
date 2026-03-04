from __future__ import annotations

from pathlib import Path

import pandas as pd


def assert_file_exists(path: Path) -> None:
    assert path.exists(), f"Expected file not found: {path}"


def assert_no_overlap(overlap_summary: dict[str, list[str] | int]) -> None:
    raw_value = overlap_summary.get("overlap_count", 0)
    overlap_count = int(raw_value) if isinstance(raw_value, int) else 0
    assert overlap_count == 0, f"Overlap sessions still remain: {overlap_count}"


def assert_tables_non_empty(tables: dict[str, pd.DataFrame]) -> None:
    assert all(table.shape[0] > 0 for table in tables.values()), "At least one table has zero rows."


def assert_percent_consistency(
    count_df: pd.DataFrame,
    percent_df: pd.DataFrame,
    decimals: int = 1,
) -> None:
    recomputed_parts: list[pd.DataFrame] = []
    for top_level in count_df.columns.get_level_values(0).unique():
        subset = count_df.xs(top_level, axis=1, level=0, drop_level=False)
        denominator = subset.sum(axis=1).replace(0, pd.NA)
        recomputed_parts.append((subset.div(denominator, axis=0) * 100).round(decimals))

    recomputed = pd.concat(recomputed_parts, axis=1).sort_index(axis=1, level=[0, 1])
    observed = percent_df.sort_index(axis=1, level=[0, 1])
    recomputed = recomputed.reindex(index=observed.index, columns=observed.columns)
    mask = recomputed.fillna(-9999).round(decimals) != observed.fillna(-9999).round(decimals)
    assert int(mask.sum().sum()) == 0, "Percent table is inconsistent with count table."


def assert_sheet_names(path: Path, expected_names: list[str]) -> None:
    wb = pd.ExcelFile(path)
    for name in expected_names:
        assert name in wb.sheet_names, f"Missing sheet: {name}"
