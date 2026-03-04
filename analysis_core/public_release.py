from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import shutil
from typing import Iterable
import unicodedata

import pandas as pd


PUBLIC_RELEASE_VERSION = "1.0.0"

PUBLIC_SOURCE_FILES: tuple[tuple[str, str, bool], ...] = (
    ("frequency_tables_current.xlsx", "frequency_tables_current.xlsx", False),
    ("Question Task Demographic Data - Summary Tables.xlsx", "Question Task Demographic Data - Summary Tables.xlsx", True),
    ("v1_reliability_report.md", "v1_reliability_report.md", False),
)

TEXT_COLUMN_NAMES = {
    "text",
    "raw_text",
    "transcript",
    "utterance_text",
}

PROHIBITED_COLUMN_PATTERNS = (
    r"\bisim\b",
    r"\bsoyisim\b",
    r"\bname\b",
    r"\bbirth\s*date\b",
    r"\bdogum\b",
    r"\bemail\b",
    r"\bphone\b",
    r"\badres\b",
    r"\bcity\b",
    r"\bsehir\b",
    r"\bşehir\b",
    r"\boccupation\b",
    r"\bmeslek\b",
)

PROHIBITED_VALUE_PATTERNS = (
    r"\bisim\b",
    r"\bsoyisim\b",
    r"\bbirth\s*date\b",
    r"\bdogum\b",
    r"\bemail\b",
    r"\bphone\b",
    r"\badres\b",
    r"\bcity\b",
    r"\bsehir\b",
    r"\bşehir\b",
    r"\boccupation\b",
    r"\bmeslek\b",
    r"\bne iş yapıyorsunuz\b",
)


@dataclass(frozen=True)
class ReleaseArtifact:
    path: Path
    sha256: str
    size_bytes: int


@dataclass(frozen=True)
class PublicReleaseBuildResult:
    release_dir: Path
    manifest_path: Path
    qa_report_path: Path
    checksums_path: Path
    artifacts: list[ReleaseArtifact]
    violations: list[dict[str, object]]


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _has_pattern(text: object, patterns: Iterable[str]) -> bool:
    raw = str(text).strip().lower()
    value = "".join(
        ch for ch in unicodedata.normalize("NFKD", raw)
        if not unicodedata.combining(ch)
    )
    if not value:
        return False
    return any(re.search(pattern, value) is not None for pattern in patterns)


def _prohibited_columns(columns: Iterable[object]) -> list[str]:
    out: list[str] = []
    for col in columns:
        col_text = str(col).strip()
        low = col_text.lower()
        if low in TEXT_COLUMN_NAMES:
            out.append(col_text)
            continue
        if _has_pattern(col_text, PROHIBITED_COLUMN_PATTERNS):
            out.append(col_text)
    return out


def sanitize_dataframe(df: pd.DataFrame) -> tuple[pd.DataFrame, list[str], int]:
    out = df.copy()
    bad_cols = _prohibited_columns(out.columns)
    if bad_cols:
        out = out.drop(columns=[col for col in bad_cols if col in out.columns], errors="ignore")

    removed_rows = 0
    for key_col in ("variable", "category"):
        if key_col in out.columns:
            mask = out[key_col].map(lambda x: _has_pattern(x, PROHIBITED_VALUE_PATTERNS))
            removed_rows += int(mask.sum())
            out = out.loc[~mask].copy()

    return out, bad_cols, removed_rows


def sanitize_workbook(input_path: Path, output_path: Path) -> tuple[dict[str, list[str]], dict[str, int]]:
    wb = pd.ExcelFile(input_path)
    removed_cols_by_sheet: dict[str, list[str]] = {}
    removed_rows_by_sheet: dict[str, int] = {}

    with pd.ExcelWriter(output_path, engine="xlsxwriter") as writer:
        for sheet in wb.sheet_names:
            df = wb.parse(sheet)
            clean_df, removed_cols, removed_rows = sanitize_dataframe(df)
            clean_df.to_excel(writer, sheet_name=sheet, index=False)
            removed_cols_by_sheet[sheet] = removed_cols
            removed_rows_by_sheet[sheet] = removed_rows

    return removed_cols_by_sheet, removed_rows_by_sheet


def _scan_markdown_for_prohibited(path: Path) -> list[str]:
    text = path.read_text(encoding="utf-8", errors="ignore")
    violations: list[str] = []
    for pattern in PROHIBITED_VALUE_PATTERNS:
        if re.search(pattern, text.lower()) is not None:
            violations.append(pattern)
    return violations


def _scan_release_xlsx_for_violations(path: Path) -> list[dict[str, object]]:
    violations: list[dict[str, object]] = []
    wb = pd.ExcelFile(path)
    for sheet in wb.sheet_names:
        df = wb.parse(sheet)
        bad_cols = _prohibited_columns(df.columns)
        if bad_cols:
            violations.append(
                {
                    "type": "prohibited_columns",
                    "file": str(path),
                    "sheet": sheet,
                    "columns": bad_cols,
                }
            )
        for key_col in ("variable", "category"):
            if key_col not in df.columns:
                continue
            mask = df[key_col].map(lambda x: _has_pattern(x, PROHIBITED_VALUE_PATTERNS))
            if int(mask.sum()) > 0:
                violations.append(
                    {
                        "type": "prohibited_values",
                        "file": str(path),
                        "sheet": sheet,
                        "column": key_col,
                        "count": int(mask.sum()),
                    }
                )
    return violations


def _collect_release_artifacts(release_dir: Path) -> list[ReleaseArtifact]:
    artifacts: list[ReleaseArtifact] = []
    for path in sorted(release_dir.rglob("*")):
        if not path.is_file():
            continue
        if path.name in {"manifest_public.json", "qa_public.json", "checksums_sha256.txt"}:
            continue
        artifacts.append(
            ReleaseArtifact(
                path=path,
                sha256=sha256_file(path),
                size_bytes=int(path.stat().st_size),
            )
        )
    return artifacts


def _write_checksums(path: Path, artifacts: list[ReleaseArtifact]) -> None:
    lines = [f"{artifact.sha256}  {artifact.path.as_posix()}" for artifact in artifacts]
    path.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")


def build_public_release(project_root: Path) -> PublicReleaseBuildResult:
    root = project_root.resolve()
    release_dir = root / "release" / "public"
    release_dir.mkdir(parents=True, exist_ok=True)

    removed_columns: dict[str, dict[str, list[str]]] = {}
    removed_rows: dict[str, dict[str, int]] = {}
    source_records: list[dict[str, object]] = []

    for src_name, out_name, sanitize in PUBLIC_SOURCE_FILES:
        src = root / src_name
        dst = release_dir / out_name
        if not src.exists():
            raise FileNotFoundError(f"Required public source missing: {src}")
        source_records.append({"source": str(src), "destination": str(dst), "sanitize": sanitize})

        if sanitize and src.suffix.lower() == ".xlsx":
            cols, rows = sanitize_workbook(src, dst)
            removed_columns[out_name] = cols
            removed_rows[out_name] = rows
        else:
            shutil.copy2(src, dst)

    synthetic_src = root / "data_public" / "synthetic"
    synthetic_dst = release_dir / "synthetic"
    if synthetic_dst.exists():
        shutil.rmtree(synthetic_dst)
    if synthetic_src.exists():
        shutil.copytree(synthetic_src, synthetic_dst)

    violations: list[dict[str, object]] = []
    for xlsx_path in sorted(release_dir.glob("*.xlsx")):
        violations.extend(_scan_release_xlsx_for_violations(xlsx_path))

    for md_path in sorted(release_dir.glob("*.md")):
        patterns = _scan_markdown_for_prohibited(md_path)
        if patterns:
            violations.append(
                {
                    "type": "prohibited_markdown_terms",
                    "file": str(md_path),
                    "patterns": patterns,
                }
            )

    artifacts = _collect_release_artifacts(release_dir)
    checksums_path = release_dir / "checksums_sha256.txt"
    _write_checksums(checksums_path, artifacts)

    qa = {
        "release_version": PUBLIC_RELEASE_VERSION,
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "checks": {
            "sources_present": True,
            "prohibited_columns_absent": len(violations) == 0,
            "checksums_written": checksums_path.exists(),
        },
        "removed_columns": removed_columns,
        "removed_rows": removed_rows,
        "violations": violations,
    }
    qa_report_path = release_dir / "qa_public.json"
    qa_report_path.write_text(json.dumps(qa, indent=2, ensure_ascii=True), encoding="utf-8")

    manifest = {
        "release_version": PUBLIC_RELEASE_VERSION,
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "assumptions": [
            "Public release excludes direct identifiers and raw transcript text.",
            "Restricted raw data is not distributed in the public bundle.",
            "Sanitization applies to demographic summary workbook before export.",
        ],
        "policy": {
            "data_access_model": "tiered_open_restricted",
            "public_data_policy": "no_raw_text_or_direct_identifiers",
        },
        "source_records": source_records,
        "artifacts": [
            {
                "path": str(artifact.path),
                "sha256": artifact.sha256,
                "size_bytes": artifact.size_bytes,
            }
            for artifact in artifacts
        ],
        "checksums_path": str(checksums_path),
        "qa_report_path": str(qa_report_path),
    }
    manifest_path = release_dir / "manifest_public.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=True), encoding="utf-8")

    if violations:
        raise ValueError(f"Public release privacy checks failed: {violations}")

    return PublicReleaseBuildResult(
        release_dir=release_dir,
        manifest_path=manifest_path,
        qa_report_path=qa_report_path,
        checksums_path=checksums_path,
        artifacts=artifacts,
        violations=violations,
    )


def check_public_release(project_root: Path) -> PublicReleaseBuildResult:
    root = project_root.resolve()
    release_dir = root / "release" / "public"
    manifest_path = release_dir / "manifest_public.json"
    qa_report_path = release_dir / "qa_public.json"
    checksums_path = release_dir / "checksums_sha256.txt"

    for path in (manifest_path, qa_report_path, checksums_path):
        if not path.exists():
            raise FileNotFoundError(f"Expected public release artifact missing: {path}")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    required_manifest_keys = {"release_version", "created_at_utc", "assumptions", "policy", "artifacts"}
    missing_keys = sorted(required_manifest_keys - set(manifest.keys()))
    if missing_keys:
        raise ValueError(f"Manifest missing required keys: {missing_keys}")

    artifacts = _collect_release_artifacts(release_dir)
    by_path = {str(artifact.path): artifact for artifact in artifacts}
    manifest_artifacts = manifest.get("artifacts", [])
    if not manifest_artifacts:
        raise ValueError("Manifest has no artifacts.")

    checksum_lines = checksums_path.read_text(encoding="utf-8").strip().splitlines()
    checksum_map: dict[str, str] = {}
    for line in checksum_lines:
        if "  " not in line:
            continue
        sha, path_text = line.split("  ", 1)
        checksum_map[path_text.strip()] = sha.strip()

    violations: list[dict[str, object]] = []
    for xlsx_path in sorted(release_dir.glob("*.xlsx")):
        violations.extend(_scan_release_xlsx_for_violations(xlsx_path))
    for md_path in sorted(release_dir.glob("*.md")):
        patterns = _scan_markdown_for_prohibited(md_path)
        if patterns:
            violations.append(
                {
                    "type": "prohibited_markdown_terms",
                    "file": str(md_path),
                    "patterns": patterns,
                }
            )

    for record in manifest_artifacts:
        path = record.get("path")
        sha = record.get("sha256")
        if path not in by_path:
            raise ValueError(f"Manifest artifact not found on disk: {path}")
        if by_path[path].sha256 != sha:
            raise ValueError(f"Manifest checksum mismatch for {path}")
        if checksum_map.get(path) != sha:
            raise ValueError(f"Checksums file mismatch for {path}")

    if violations:
        raise ValueError(f"Public release privacy checks failed: {violations}")

    return PublicReleaseBuildResult(
        release_dir=release_dir,
        manifest_path=manifest_path,
        qa_report_path=qa_report_path,
        checksums_path=checksums_path,
        artifacts=artifacts,
        violations=violations,
    )
