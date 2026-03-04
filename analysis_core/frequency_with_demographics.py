from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

import pandas as pd

from .config import FrequencyWithDemographicsConfig


@dataclass(frozen=True)
class FrequencyWithDemographicsRun:
    demographics_lookup: pd.DataFrame
    demographics_summary: pd.DataFrame
    enriched_tables: dict[str, pd.DataFrame]
    coverage_df: pd.DataFrame
    sheet_names: list[str]


def normalize_participant_id(value: object) -> str:
    text = str(value).strip()
    if not text or text.lower() == "nan":
        return ""
    return text


def prepare_demographics_sheet(df: pd.DataFrame, id_column: str) -> pd.DataFrame:
    prepared = df.copy()
    prepared[id_column] = prepared[id_column].map(normalize_participant_id)
    prepared = prepared[prepared[id_column] != ""].copy()
    prepared = prepared.drop_duplicates(subset=[id_column], keep="first")
    prepared = prepared.set_index(id_column, drop=False)
    return prepared


def build_demographics_lookup(config: FrequencyWithDemographicsConfig) -> tuple[pd.DataFrame, pd.DataFrame]:
    wb = pd.ExcelFile(config.demographics_xlsx)

    primary_raw = wb.parse(config.primary_demographics_sheet)
    fallback_raw = wb.parse(config.fallback_demographics_sheet)

    primary = prepare_demographics_sheet(primary_raw, config.id_column)
    fallback = prepare_demographics_sheet(fallback_raw, config.id_column)

    combined = primary.combine_first(fallback).copy()
    combined["demographics_source"] = combined.index.map(
        lambda pid: config.primary_demographics_sheet if pid in primary.index else config.fallback_demographics_sheet
    )

    summary = pd.DataFrame(
        [
            {"metric": "primary_rows", "value": int(len(primary))},
            {"metric": "fallback_rows", "value": int(len(fallback))},
            {"metric": "combined_rows", "value": int(len(combined))},
            {"metric": "fallback_only_rows", "value": int(len(set(fallback.index) - set(primary.index)))},
        ]
    )
    return combined, summary


def detect_index_col_count(frequency_path: Path, sheet_name: str) -> int:
    preview = pd.read_excel(frequency_path, sheet_name=sheet_name, header=[0, 1], nrows=3)
    count = 0
    for col in preview.columns:
        if str(col[0]).startswith("Unnamed:"):
            count += 1
        else:
            break
    return max(1, count)


def load_frequency_sheet(frequency_path: Path, sheet_name: str) -> pd.DataFrame:
    index_count = detect_index_col_count(frequency_path, sheet_name)
    return pd.read_excel(
        frequency_path,
        sheet_name=sheet_name,
        header=[0, 1],
        index_col=list(range(index_count)),
    )


def session_id_level_position(index_names: Sequence[object]) -> int:
    names = [str(name) for name in index_names]
    if "session_id" in names:
        return names.index("session_id")
    return 0


def participant_ids_from_index(df: pd.DataFrame) -> pd.Series:
    level = session_id_level_position(df.index.names)
    session_values = df.index.get_level_values(level).map(str)
    participant_ids = session_values.map(lambda value: value.split("_")[0].strip())
    return pd.Series(participant_ids, index=df.index, name="participant_id")


def enrich_frequency_sheet(freq_df: pd.DataFrame, demographics_df: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    participant_ids = participant_ids_from_index(freq_df)
    demo_for_rows = demographics_df.reindex(participant_ids.values).reset_index(drop=True)
    participant_df = pd.DataFrame({"participant_id": participant_ids.values})
    demo_for_rows = pd.concat([participant_df, demo_for_rows], axis=1)
    demo_for_rows.index = freq_df.index

    if "ID" in demo_for_rows.columns:
        missing_count = int(demo_for_rows["ID"].isna().sum())
    else:
        missing_count = int((demo_for_rows["participant_id"] == "").sum())

    demo_columns = pd.MultiIndex.from_tuples([("demographics", str(col)) for col in demo_for_rows.columns])
    demo_block = pd.DataFrame(demo_for_rows.values, index=freq_df.index, columns=demo_columns)
    enriched = pd.concat([freq_df, demo_block], axis=1)
    return enriched, missing_count


def is_session_based_sheet(frequency_path: Path, sheet_name: str) -> bool:
    preview = pd.read_excel(frequency_path, sheet_name=sheet_name, header=[0, 1], nrows=2)
    for col in preview.columns:
        if "session_id" in (str(col[0]), str(col[1])):
            return True
    return False


def run_frequency_with_demographics(config: FrequencyWithDemographicsConfig) -> FrequencyWithDemographicsRun:
    demographics_lookup, demographics_summary = build_demographics_lookup(config)
    freq_wb = pd.ExcelFile(config.frequency_xlsx)

    enriched_tables: dict[str, pd.DataFrame] = {}
    sheet_is_session_based: dict[str, bool] = {}
    coverage_rows: list[dict[str, object]] = []

    for sheet_name in freq_wb.sheet_names:
        if is_session_based_sheet(config.frequency_xlsx, sheet_name):
            freq_df = load_frequency_sheet(config.frequency_xlsx, sheet_name)
            enriched_df, missing_count = enrich_frequency_sheet(freq_df, demographics_lookup)
            enriched_tables[sheet_name] = enriched_df
            sheet_is_session_based[sheet_name] = True
            coverage_rows.append(
                {
                    "sheet": sheet_name,
                    "rows": int(len(freq_df)),
                    "missing_demographics_rows": int(missing_count),
                    "sheet_enriched": True,
                }
            )
        else:
            passthrough_df = pd.read_excel(config.frequency_xlsx, sheet_name=sheet_name)
            enriched_tables[sheet_name] = passthrough_df
            sheet_is_session_based[sheet_name] = False
            coverage_rows.append(
                {
                    "sheet": sheet_name,
                    "rows": int(len(passthrough_df)),
                    "missing_demographics_rows": 0,
                    "sheet_enriched": False,
                }
            )

    with pd.ExcelWriter(config.output_xlsx, engine="xlsxwriter") as writer:
        for sheet_name in freq_wb.sheet_names:
            write_index = sheet_is_session_based.get(sheet_name, False)
            enriched_tables[sheet_name].to_excel(writer, sheet_name=sheet_name, index=write_index)

    return FrequencyWithDemographicsRun(
        demographics_lookup=demographics_lookup,
        demographics_summary=demographics_summary,
        enriched_tables=enriched_tables,
        coverage_df=pd.DataFrame(coverage_rows),
        sheet_names=list(freq_wb.sheet_names),
    )
