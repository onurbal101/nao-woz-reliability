from __future__ import annotations

from collections import OrderedDict
from dataclasses import dataclass
import re

import pandas as pd

from .config import DemographicAggregationConfig


@dataclass(frozen=True)
class DemographicAggregationRun:
    processed_sheets: dict[str, pd.DataFrame]
    scale_map_by_sheet: dict[str, OrderedDict[str, list[str]]]
    aggregation_summary: pd.DataFrame


def excel_col_to_zero_index(col: str) -> int:
    total = 0
    for char in col.strip().upper():
        if not ("A" <= char <= "Z"):
            raise ValueError(f"Invalid Excel column label: {col}")
        total = total * 26 + (ord(char) - ord("A") + 1)
    return total - 1


def infer_scale_name(column_name: object) -> str | None:
    token = str(column_name).strip()
    if not token or token.lower().startswith("unnamed"):
        return None
    token_head = token.split("_", 1)[0]
    match = re.match(r"^([A-Za-z]+)\d+$", token_head)
    if not match:
        return None
    return match.group(1)


def detect_scale_columns(columns: list[object], start_idx: int) -> OrderedDict[str, list[str]]:
    scale_map: OrderedDict[str, list[str]] = OrderedDict()
    for column in columns[start_idx:]:
        scale_name = infer_scale_name(column)
        if scale_name is None:
            continue
        scale_map.setdefault(scale_name, []).append(str(column))
    return scale_map


def append_scale_aggregates(df: pd.DataFrame, start_idx: int) -> tuple[pd.DataFrame, OrderedDict[str, list[str]]]:
    out = df.copy()
    scale_map = detect_scale_columns(list(out.columns), start_idx)

    for scale_name, scale_columns in scale_map.items():
        numeric = out[scale_columns].apply(pd.to_numeric, errors="coerce")
        out[f"{scale_name}_sum"] = numeric.sum(axis=1, skipna=True, min_count=1)
        out[f"{scale_name}_avg"] = numeric.mean(axis=1, skipna=True)

    return out, scale_map


def run_demographic_aggregation(config: DemographicAggregationConfig) -> DemographicAggregationRun:
    start_idx = excel_col_to_zero_index(config.scale_start_column_excel)
    workbook = pd.ExcelFile(config.input_xlsx)

    processed: dict[str, pd.DataFrame] = {}
    scale_map_by_sheet: dict[str, OrderedDict[str, list[str]]] = {}
    summary_rows: list[dict[str, object]] = []

    for sheet in workbook.sheet_names:
        df = workbook.parse(sheet)
        out_df, scale_map = append_scale_aggregates(df, start_idx)
        processed[sheet] = out_df
        scale_map_by_sheet[sheet] = scale_map

        summary_rows.append(
            {
                "sheet": sheet,
                "rows": int(len(df)),
                "columns_before": int(len(df.columns)),
                "columns_after": int(len(out_df.columns)),
                "scales_detected": ", ".join(scale_map.keys()),
                "n_scales": int(len(scale_map)),
            }
        )

    with pd.ExcelWriter(config.output_xlsx, engine="xlsxwriter") as writer:
        for sheet, out_df in processed.items():
            out_df.to_excel(writer, sheet_name=sheet, index=False)

    return DemographicAggregationRun(
        processed_sheets=processed,
        scale_map_by_sheet=scale_map_by_sheet,
        aggregation_summary=pd.DataFrame(summary_rows),
    )
