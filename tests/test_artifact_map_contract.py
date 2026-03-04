from __future__ import annotations

from pathlib import Path
import re


ROOT = Path(__file__).resolve().parents[1]


def test_artifact_map_has_rows_and_valid_source_paths() -> None:
    artifact_map = ROOT / "docs" / "ARTIFACT_MAP.md"
    assert artifact_map.exists()

    lines = artifact_map.read_text(encoding="utf-8").splitlines()
    table_lines = [line for line in lines if line.strip().startswith("|")]
    assert len(table_lines) >= 3  # header + separator + at least one data row

    data_lines = table_lines[2:]
    assert data_lines, "Artifact map has no data rows."

    for line in data_lines:
        parts = [part.strip() for part in line.strip("|").split("|")]
        assert len(parts) >= 7
        source_field = parts[2]

        # Accept either notebook/module paths or script paths inside backticks.
        match = re.findall(r"`([^`]+)`", source_field)
        if not match:
            continue
        for rel in match:
            src_path = ROOT / rel
            assert src_path.exists(), f"Referenced source path not found: {rel}"
