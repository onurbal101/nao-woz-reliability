from __future__ import annotations

from pathlib import Path
import re
from typing import Mapping, Sequence

import pandas as pd

from .schemas import validate_sheet_contracts


KNOWN_SHEET_ALIASES: dict[str, str] = {
    "count_session": "count_session",
    "count_session_condition": "count_session_condition",
    "count_session_condition_item": "count_session_condition_item",
    "percent_session": "percent_session",
    "percent_session_condition": "percent_session_condition",
    "percent_session_condition_item": "percent_session_condition_item",
    "count_percent_session": "count_percent_session",
    "count_percent_session_condition": "count_percent_session_condition",
    "count_percent_sess_cond_item": "count_percent_sess_cond_item",
    "count_session_if_fact": "count_session_if_fact",
    "count_session_condition_if_fact": "count_session_condition_if_fact",
    "count_session_cond_item_if_fact": "count_session_cond_item_if_fact",
    "percent_session_if_fact": "percent_session_if_fact",
    "percent_session_condition_if_fact": "percent_sess_cond_if_fact",
    "percent_session_cond_item_if_fact": "percent_sess_cond_item_if",
    "count_percent_session_if_fact": "count_percent_session_if_fact",
    "count_percent_session_condition_if_fact": "count_pct_sess_cond_if_fact",
    "count_percent_sess_cond_item_if_fact": "count_pct_sess_cond_item_if",
    "summary_stats": "summary_stats",
}


def safe_sheet_name(raw_name: str, used_names: set[str]) -> str:
    cleaned = re.sub(r"[\[\]\*\?/\\:]", "", str(raw_name).strip())
    base_name = (cleaned or "sheet")[:31]
    if base_name not in used_names:
        used_names.add(base_name)
        return base_name

    i = 2
    while True:
        suffix = f"_{i}"
        candidate = base_name[: 31 - len(suffix)] + suffix
        if candidate not in used_names:
            used_names.add(candidate)
            return candidate
        i += 1


def resolve_sheet_aliases(
    logical_names: Sequence[str],
    predefined_aliases: Mapping[str, str] | None = None,
) -> dict[str, str]:
    alias_source = dict(KNOWN_SHEET_ALIASES)
    if predefined_aliases:
        alias_source.update({str(k): str(v) for k, v in predefined_aliases.items()})

    used_names: set[str] = set()
    alias_map: dict[str, str] = {}
    for logical_name in logical_names:
        preferred = alias_source.get(logical_name, logical_name)
        alias_map[logical_name] = safe_sheet_name(preferred, used_names)
    return alias_map


def write_workbook(
    output_path: Path,
    sheets: list[tuple[str, pd.DataFrame]],
    predefined_aliases: Mapping[str, str] | None = None,
) -> dict[str, str]:
    alias_map = resolve_sheet_aliases([name for name, _ in sheets], predefined_aliases=predefined_aliases)
    _ = validate_sheet_contracts(sheets, alias_map)

    used_names: set[str] = set()
    with pd.ExcelWriter(output_path, engine="xlsxwriter") as writer:
        for raw_name, table in sheets:
            requested_sheet = alias_map[raw_name]
            sheet_name = safe_sheet_name(requested_sheet, used_names)
            # Keep index for pivot-style tables, but avoid synthetic index columns in flat summary tables.
            write_index = raw_name != "summary_stats"
            table.to_excel(writer, sheet_name=sheet_name, index=write_index)
    return alias_map
