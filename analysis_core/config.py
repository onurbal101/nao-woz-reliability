from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Sequence


@dataclass(frozen=True)
class FrequencyConfig:
    data_root: Path = Path(".")
    include_groups: tuple[str, ...] = ("Busra_V1", "Zeynep_V1")
    preferred_coder_for_overlap: str = "busra"

    include_conditions: tuple[str, ...] = ("informative", "non-informative")
    speaker_filter: str | None = "CHI"
    exclude_items: tuple[str, ...] = ()
    drop_question_without_target: bool = True

    output_xlsx: Path = Path("frequency_tables_current.xlsx")
    ignored_output_files: tuple[str, ...] = (
        "coding_disagreements_grouped.xlsx",
        "frequency_tables_current.xlsx",
    )

    columns_to_count: tuple[str, ...] = (
        "condition",
        "item",
        "linguistic_type",
        "question_type",
        "question_target",
        "question_content",
        "level",
    )
    multi_select_columns: tuple[str, ...] = (
        "question_type",
        "question_target",
        "question_content",
    )
    allowed_if_fact: tuple[str, ...] = ("elicited", "not elicited")
    allowed_linguistic_type: tuple[str, ...] = ("question", "statement")
    allowed_question_target: tuple[str, ...] = (
        "fact",
        "label",
        "explanation",
        "robot-related",
        "non-information",
    )
    reject_category_drift: bool = True
    schema_strict: bool = False
    schema_max_errors: int = 200


@dataclass(frozen=True)
class ReliabilityConfig:
    busra_dir: Path = Path("./Busra_V1")
    zeynep_dir: Path = Path("./Zeynep_V1")
    accepted_conditions: tuple[str, ...] = ("informative", "non-informative")
    speaker: str = "CHI"
    require_non_empty_item: bool = True
    key_columns: tuple[str, ...] = ("id_norm", "Line ID", "Start Time", "End Time", "Speaker")
    coded_columns: tuple[str, ...] = (
        "condition",
        "item",
        "linguistic_type",
        "question_type",
        "question_target",
        "question_content",
        "level",
        "if_fact",
        "fact_id",
    )
    grouped_disagreements_xlsx: Path = Path("./coding_disagreements_grouped.xlsx")
    report_markdown: Path = Path("./v1_reliability_report.md")
    allowed_if_fact: tuple[str, ...] = ("elicited", "not elicited")
    allowed_linguistic_type: tuple[str, ...] = ("question", "statement")
    allowed_question_target: tuple[str, ...] = (
        "fact",
        "label",
        "explanation",
        "robot-related",
        "non-information",
    )
    reject_category_drift: bool = True
    schema_strict: bool = False
    schema_max_errors: int = 200


@dataclass(frozen=True)
class DemographicSummaryConfig:
    input_xlsx: Path = Path("Question Task Demographic Data - Aggregated.xlsx")
    output_xlsx: Path = Path("Question Task Demographic Data - Summary Tables.xlsx")
    sheets_to_process: tuple[str, ...] = ("all participants", "participants with demographic i")
    age_text_column: str = "Age"
    age_years_column: str = "Age_years_from_Age"
    item_prefixes: tuple[str, ...] = (
        "M",
        "T",
        "CG",
        "SSG",
        "CCG",
        "Warmth",
        "Obedience",
        "Punishment",
        "Inductive",
    )

    clean_max_unique_count: int = 20
    clean_max_unique_ratio: float = 0.60
    clean_max_avg_text_length: float = 35.0
    clean_exclude_name_tokens: tuple[str, ...] = (
        "id",
        "name",
        "isim",
        "soyisim",
        "dogum",
        "birth",
        "date",
        "acikla",
        "explain",
        "email",
        "phone",
        "okul",
    )
    schema_strict: bool = False
    schema_max_errors: int = 200


@dataclass(frozen=True)
class DemographicAggregationConfig:
    input_xlsx: Path = Path("Question Task Demographic Data.xlsx")
    output_xlsx: Path = Path("Question Task Demographic Data - Aggregated.xlsx")
    scale_start_column_excel: str = "BB"


@dataclass(frozen=True)
class FrequencyWithDemographicsConfig:
    demographics_xlsx: Path = Path("Question Task Demographic Data - Aggregated.xlsx")
    frequency_xlsx: Path = Path("frequency_tables_current.xlsx")
    output_xlsx: Path = Path("frequency_tables_current_with_demographics.xlsx")
    primary_demographics_sheet: str = "participants with demographic i"
    fallback_demographics_sheet: str = "all participants"
    id_column: str = "ID"


def ensure_existing_columns(columns: Sequence[str], required: Sequence[str]) -> list[str]:
    return [col for col in required if col in columns]
