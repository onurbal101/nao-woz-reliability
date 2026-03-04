from __future__ import annotations

import re
import unicodedata
from typing import Iterable

import pandas as pd


def normalize_token(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", str(value))
    ascii_value = normalized.encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", "", ascii_value.lower())


def natural_key(text: str) -> list[int | str]:
    return [int(part) if part.isdigit() else part.lower() for part in re.split(r"(\d+)", str(text))]


def normalize_nullable_text(series: pd.Series) -> pd.Series:
    text = series.astype("string").str.strip()
    return text.replace({"": pd.NA, "nan": pd.NA, "None": pd.NA})


def standardize_if_fact(series: pd.Series) -> pd.Series:
    cleaned = normalize_nullable_text(series)
    lowered = cleaned.str.lower()

    mapping = {
        "elicited": "elicited",
        "elicted": "elicited",
        "not elicited": "not elicited",
        "not-elicited": "not elicited",
        "non elicited": "not elicited",
        "non-elicited": "not elicited",
    }
    canonical = lowered.replace(mapping)

    keep_values = {"elicited", "not elicited"}
    return canonical.where(canonical.isin(keep_values), pd.NA)


def normalize_text_columns(df: pd.DataFrame, columns: Iterable[str]) -> pd.DataFrame:
    out = df.copy()
    for col in columns:
        if col in out.columns:
            out[col] = normalize_nullable_text(out[col])
    return out

