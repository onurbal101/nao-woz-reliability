from __future__ import annotations

from pathlib import Path
import hashlib
import json

import pandas as pd
import pytest

from analysis_core.public_release import check_public_release, sanitize_dataframe


def test_sanitize_dataframe_removes_prohibited_columns_and_values() -> None:
    df = pd.DataFrame(
        {
            "ID": [1, 2],
            "Birth Date": ["2000-01-01", "2001-01-01"],
            "Text": ["raw utterance", "another utterance"],
            "variable": ["Eğitim durumu", "İsim ve soyisminiz"],
            "category": ["Undergraduate", "Ali Veli"],
            "n": [10, 1],
        }
    )

    clean, removed_cols, removed_rows = sanitize_dataframe(df)
    assert "Birth Date" in removed_cols
    assert "Text" in removed_cols
    assert "Birth Date" not in clean.columns
    assert "Text" not in clean.columns
    assert removed_rows >= 1
    assert int(len(clean)) == 1


def test_public_release_check_rejects_text_column_in_release_xlsx(tmp_path: Path) -> None:
    release_dir = tmp_path / "release" / "public"
    release_dir.mkdir(parents=True, exist_ok=True)

    bad_xlsx = release_dir / "bad.xlsx"
    with pd.ExcelWriter(bad_xlsx, engine="xlsxwriter") as writer:
        pd.DataFrame({"Text": ["raw transcript"], "value": [1]}).to_excel(writer, index=False, sheet_name="sheet1")

    digest = hashlib.sha256(bad_xlsx.read_bytes()).hexdigest()
    manifest = {
        "release_version": "1.0.0",
        "created_at_utc": "2026-03-04T00:00:00+00:00",
        "assumptions": [],
        "policy": {},
        "artifacts": [
            {
                "path": str(bad_xlsx),
                "sha256": digest,
                "size_bytes": int(bad_xlsx.stat().st_size),
            }
        ],
    }
    (release_dir / "manifest_public.json").write_text(
        json.dumps(manifest),
        encoding="utf-8",
    )
    (release_dir / "qa_public.json").write_text('{"checks":{}}', encoding="utf-8")
    (release_dir / "checksums_sha256.txt").write_text(f"{digest}  {bad_xlsx}\n", encoding="utf-8")

    with pytest.raises(ValueError, match="privacy checks failed"):
        check_public_release(tmp_path)
