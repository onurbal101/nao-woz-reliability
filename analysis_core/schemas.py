from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import pandas as pd
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator


class FrequencyInputRow(BaseModel):
    model_config = ConfigDict(extra="ignore", populate_by_name=True)

    line_id: str | int = Field(alias="Line ID")
    speaker: str = Field(alias="Speaker")
    text: str | None = Field(default=None, alias="Text")
    condition: str | None = Field(default=None, alias="condition")
    item: str | None = Field(default=None, alias="item")
    linguistic_type: str | None = Field(default=None, alias="linguistic_type")
    question_type: str | None = Field(default=None, alias="question_type")
    question_target: str | None = Field(default=None, alias="question_target")
    question_content: str | None = Field(default=None, alias="question_content")
    level: str | None = Field(default=None, alias="level")
    if_fact: str | None = Field(default=None, alias="if_fact")
    fact_id: str | int | None = Field(default=None, alias="fact_id")
    session_id: str = Field(alias="session_id")
    coder_group: str = Field(alias="coder_group")
    coder_role: str = Field(alias="coder_role")

    @field_validator("speaker", "condition", "item", "linguistic_type", "question_type", "question_target", "question_content", "level", "if_fact", mode="before")
    @classmethod
    def _strip_str(cls, value: object) -> object:
        if value is None:
            return None
        text = str(value).strip()
        return None if text == "" or text.lower() == "nan" else text

    @field_validator("speaker", "session_id", "coder_group", "coder_role")
    @classmethod
    def _required_non_empty_str(cls, value: str) -> str:
        text = str(value).strip()
        if not text:
            raise ValueError("required string field cannot be empty")
        return text


class ReliabilityInputRow(BaseModel):
    model_config = ConfigDict(extra="ignore", populate_by_name=True)

    id_norm: str = Field(alias="id_norm")
    line_id: str | int = Field(alias="Line ID")
    start_time: str | float | int | None = Field(default=None, alias="Start Time")
    end_time: str | float | int | None = Field(default=None, alias="End Time")
    speaker: str = Field(alias="Speaker")
    condition: str | None = Field(default=None, alias="condition")
    item: str | None = Field(default=None, alias="item")
    linguistic_type: str | None = Field(default=None, alias="linguistic_type")
    question_type: str | None = Field(default=None, alias="question_type")
    question_target: str | None = Field(default=None, alias="question_target")
    question_content: str | None = Field(default=None, alias="question_content")
    level: str | None = Field(default=None, alias="level")
    if_fact: str | None = Field(default=None, alias="if_fact")
    fact_id: str | int | None = Field(default=None, alias="fact_id")

    @field_validator("id_norm", "speaker")
    @classmethod
    def _required_non_empty_reliability_fields(cls, value: str) -> str:
        text = str(value).strip()
        if not text:
            raise ValueError("required field cannot be empty")
        return text


class DemographicInputRow(BaseModel):
    model_config = ConfigDict(extra="allow", populate_by_name=True)
    id: str | None = Field(default=None, alias="ID")
    age: str | None = Field(default=None, alias="Age")


class FilterConfigModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    include_conditions: tuple[str, ...]
    speaker_filter: str | None
    exclude_items: tuple[str, ...]
    drop_question_without_target: bool

    @field_validator("include_conditions")
    @classmethod
    def _non_empty_conditions(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        if not value:
            raise ValueError("include_conditions cannot be empty")
        return value


class SheetContractModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    logical_name: str
    physical_name: str
    n_rows: int
    n_columns: int

    @field_validator("physical_name")
    @classmethod
    def _sheet_name_limit(cls, value: str) -> str:
        if len(value) > 31:
            raise ValueError("Excel sheet name exceeds 31-char limit")
        return value

    @field_validator("n_rows", "n_columns")
    @classmethod
    def _non_negative(cls, value: int) -> int:
        if value < 0:
            raise ValueError("row/column counts must be non-negative")
        return value


class ArtifactRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    canonical_path: str
    run_copy_path: str
    sha256: str
    size_bytes: int


class RunManifestModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    run_id: str
    workflow_slug: str
    created_at_utc: datetime
    project_root: str
    git_hash: str
    assumptions: list[str]
    filters: dict[str, Any]
    schema_version: str
    denominator_policy: str
    sheet_aliases: dict[str, str]
    artifact_records: list[ArtifactRecord]
    row_counts: dict[str, int]
    dropped_row_counts: dict[str, int]
    warnings: list[str]
    software_versions: dict[str, str]

    @field_validator("created_at_utc", mode="before")
    @classmethod
    def _ensure_datetime(cls, value: Any) -> datetime:
        if isinstance(value, datetime):
            return value
        return datetime.fromisoformat(str(value))

    @model_validator(mode="after")
    def _ensure_tz(self) -> "RunManifestModel":
        if self.created_at_utc.tzinfo is None:
            object.__setattr__(self, "created_at_utc", self.created_at_utc.replace(tzinfo=timezone.utc))
        return self


class QAReportModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    run_id: str
    checks: dict[str, bool]
    overlap_summary: dict[str, int]
    percent_consistency: dict[str, bool]
    missingness_summary: dict[str, int]
    schema_validation_failures: list[dict[str, Any]]
    notes: list[str]


def validate_rows_with_model(
    df: pd.DataFrame,
    model: type[BaseModel],
    *,
    strict: bool = True,
    max_errors: int = 200,
) -> list[dict[str, Any]]:
    errors: list[dict[str, Any]] = []
    records = df.to_dict(orient="records")
    for idx, row in enumerate(records):
        try:
            model.model_validate(row)
        except ValidationError as exc:
            errors.append(
                {
                    "row_index": idx,
                    "error_count": len(exc.errors()),
                    "errors": exc.errors(),
                }
            )
            if strict and len(errors) >= max_errors:
                break
    return errors


def validate_sheet_contracts(sheet_order: list[tuple[str, pd.DataFrame]], alias_map: dict[str, str]) -> list[SheetContractModel]:
    seen: set[str] = set()
    contracts: list[SheetContractModel] = []
    for logical_name, table in sheet_order:
        physical = alias_map[logical_name]
        if physical in seen:
            raise ValueError(f"Duplicate physical sheet name after aliasing: {physical}")
        seen.add(physical)
        contracts.append(
            SheetContractModel(
                logical_name=logical_name,
                physical_name=physical,
                n_rows=int(table.shape[0]),
                n_columns=int(table.shape[1]),
            )
        )
    return contracts
