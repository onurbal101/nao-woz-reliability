from __future__ import annotations

from pathlib import Path
import re
from typing import Iterable, Sequence

import pandas as pd

from .normalize import natural_key, normalize_token


BASE_COLUMNS: tuple[str, ...] = (
    "Line ID",
    "Start Time",
    "End Time",
    "Speaker",
    "Text",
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


def discover_excel_groups(root: Path, ignored_files: Iterable[str]) -> dict[str, list[Path]]:
    ignored = set(ignored_files)
    groups: dict[str, list[Path]] = {}

    for path in sorted(root.rglob("*.xlsx")):
        if path.name in ignored:
            continue
        rel = path.relative_to(root)
        group_name = rel.parts[0] if len(rel.parts) > 1 else "(root)"
        groups.setdefault(group_name, []).append(path)

    return groups


def select_groups(groups: dict[str, list[Path]], include_groups: Sequence[str] | None) -> dict[str, list[Path]]:
    if include_groups:
        missing = [group_name for group_name in include_groups if group_name not in groups]
        if missing:
            available = ", ".join(sorted(groups))
            raise ValueError(f"Missing include_groups={missing}. Available groups: {available}")
        return {group_name: groups[group_name] for group_name in include_groups}
    return groups


def infer_coder_role(group_name: str) -> str:
    token = normalize_token(group_name)
    if "busra" in token:
        return "busra"
    if "zeynep" in token:
        return "zeynep"
    return "unknown"


def session_id_from_stem(stem: str) -> str:
    cleaned = re.sub(r"\s+", " ", str(stem).strip())
    return re.sub(r"\s*_(BS|ZG)\s*$", "", cleaned, flags=re.IGNORECASE)


def normalize_columns(df: pd.DataFrame) -> pd.DataFrame:
    normalized = df.copy()
    normalized.columns = [str(col).strip() for col in normalized.columns]

    if "condition" not in normalized.columns and "other" in normalized.columns:
        normalized = normalized.rename(columns={"other": "condition"})

    for column in BASE_COLUMNS:
        if column not in normalized.columns:
            normalized[column] = pd.NA

    normalized = normalized.loc[:, ~normalized.columns.duplicated()]
    return normalized[list(BASE_COLUMNS)].copy()


def read_main_sheet(path: Path, coder_group: str) -> pd.DataFrame:
    main_df = pd.read_excel(path, sheet_name="Main")
    normalized = normalize_columns(main_df)

    return normalized.assign(
        file_id=path.stem.strip(),
        session_id=session_id_from_stem(path.stem),
        coder_group=coder_group,
        coder_role=infer_coder_role(coder_group),
    )


def load_selected_data(selected_groups: dict[str, list[Path]]) -> tuple[pd.DataFrame, list[tuple[str, str]]]:
    frames: list[pd.DataFrame] = []
    errors: list[tuple[str, str]] = []

    for group_name, files in selected_groups.items():
        for path in sorted(files, key=lambda p: natural_key(p.stem)):
            try:
                frames.append(read_main_sheet(path, group_name))
            except Exception as exc:  # noqa: BLE001
                errors.append((str(path), str(exc)))

    if not frames:
        raise ValueError("No Main sheets were loaded from selected groups.")

    return pd.concat(frames, ignore_index=True), errors


def summarize_session_overlap(df: pd.DataFrame) -> dict[str, list[str] | int]:
    sessions = df[["session_id", "coder_role"]].drop_duplicates()
    busra_sessions = set(sessions.loc[sessions["coder_role"] == "busra", "session_id"])
    zeynep_sessions = set(sessions.loc[sessions["coder_role"] == "zeynep", "session_id"])

    overlap_sessions = sorted(busra_sessions & zeynep_sessions)
    busra_only = sorted(busra_sessions - zeynep_sessions)
    zeynep_only = sorted(zeynep_sessions - busra_sessions)

    return {
        "busra_sessions": len(busra_sessions),
        "zeynep_sessions": len(zeynep_sessions),
        "overlap_count": len(overlap_sessions),
        "busra_only_count": len(busra_only),
        "zeynep_only_count": len(zeynep_only),
        "overlap_sessions": overlap_sessions,
        "busra_only_sessions": busra_only,
        "zeynep_only_sessions": zeynep_only,
    }


def keep_preferred_overlap_source(df: pd.DataFrame, preferred_role: str) -> pd.DataFrame:
    preferred = preferred_role.lower().strip()
    if preferred not in {"busra", "zeynep"}:
        raise ValueError("preferred_role must be 'busra' or 'zeynep'.")

    sessions_with_preferred = set(df.loc[df["coder_role"] == preferred, "session_id"].dropna().unique().tolist())
    keep_mask = (~df["session_id"].isin(sessions_with_preferred)) | (df["coder_role"] == preferred)
    return df.loc[keep_mask].copy()


def list_excel_files(directory: Path) -> list[Path]:
    return sorted(directory.glob("*.xlsx"))


def load_coder_dataframe(directory: Path, coder_label: str) -> pd.DataFrame:
    files = list_excel_files(directory)
    frames: list[pd.DataFrame] = []

    for file_path in files:
        main_df = pd.read_excel(file_path, sheet_name="Main")
        normalized = normalize_columns(main_df)
        frames.append(
            normalized.assign(
                id_raw=file_path.stem,
                id_norm=lambda frame: frame["id_raw"].map(session_id_from_stem),
                coder=coder_label,
            )
        )

    if not frames:
        raise ValueError(f"No .xlsx files found in: {directory}")

    return pd.concat(frames, ignore_index=True)

