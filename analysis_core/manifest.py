from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import csv
import hashlib
import importlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
from typing import Any

from .schemas import ArtifactRecord, QAReportModel, RunManifestModel


SCHEMA_VERSION = "1.0.0"
RUN_INDEX_COLUMNS: tuple[str, ...] = (
    "run_id",
    "workflow_slug",
    "created_at_utc",
    "manifest_path",
    "qa_report_path",
)


@dataclass(frozen=True)
class RunArtifacts:
    run_id: str
    run_dir: Path
    manifest_path: Path
    qa_report_path: Path
    environment_path: Path
    run_index_path: Path


def _safe_slug(text: str) -> str:
    cleaned = "".join(ch if ch.isalnum() else "-" for ch in str(text).strip().lower())
    cleaned = "-".join(part for part in cleaned.split("-") if part)
    return cleaned or "workflow"


def git_hash_or_nogit(project_root: Path) -> str:
    try:
        out = subprocess.check_output(
            ["git", "-C", str(project_root), "rev-parse", "--short", "HEAD"],
            text=True,
            stderr=subprocess.DEVNULL,
        )
        value = out.strip()
        return value if value else "nogit"
    except Exception:  # noqa: BLE001
        return "nogit"


def generate_run_id(workflow_slug: str, git_hash: str, now_utc: datetime | None = None) -> str:
    dt = now_utc or datetime.now(timezone.utc)
    ts = dt.strftime("%Y%m%d_%H%M%S")
    slug = _safe_slug(workflow_slug)
    suffix = git_hash if git_hash else "nogit"
    return f"{ts}_{slug}_{suffix}"


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _module_version(name: str) -> str:
    try:
        mod = importlib.import_module(name)
    except Exception:  # noqa: BLE001
        return "not_installed"
    return str(getattr(mod, "__version__", "unknown"))


def collect_software_versions() -> dict[str, str]:
    return {
        "python": platform.python_version(),
        "pandas": _module_version("pandas"),
        "numpy": _module_version("numpy"),
        "scipy": _module_version("scipy"),
        "scikit-learn": _module_version("sklearn"),
        "pydantic": _module_version("pydantic"),
        "openpyxl": _module_version("openpyxl"),
        "xlsxwriter": _module_version("xlsxwriter"),
        "nbformat": _module_version("nbformat"),
    }


def _write_environment_file(
    run_dir: Path,
    run_id: str,
    workflow_slug: str,
    software_versions: dict[str, str],
) -> Path:
    path = run_dir / "environment.txt"
    lines = [
        f"run_id={run_id}",
        f"workflow_slug={workflow_slug}",
        f"created_at_utc={datetime.now(timezone.utc).isoformat()}",
        f"platform={platform.platform()}",
        f"python_executable={sys.executable}",
        f"cwd={os.getcwd()}",
        "",
        "[software_versions]",
    ]
    for key, value in software_versions.items():
        lines.append(f"{key}={value}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def _append_run_index(run_index_path: Path, row: dict[str, str]) -> None:
    run_index_path.parent.mkdir(parents=True, exist_ok=True)
    file_exists = run_index_path.exists()

    with run_index_path.open("a", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(RUN_INDEX_COLUMNS))
        if not file_exists:
            writer.writeheader()
        writer.writerow({k: row.get(k, "") for k in RUN_INDEX_COLUMNS})


def _copy_artifact_to_run(path: Path, run_dir: Path) -> ArtifactRecord:
    resolved = path.resolve()
    digest = file_sha256(resolved)
    hashed_name = f"{resolved.stem}_{digest[:12]}{resolved.suffix}"
    dest = run_dir / hashed_name
    shutil.copy2(resolved, dest)
    return ArtifactRecord(
        canonical_path=str(resolved),
        run_copy_path=str(dest.resolve()),
        sha256=digest,
        size_bytes=int(resolved.stat().st_size),
    )


def finalize_run_artifacts(
    *,
    project_root: Path,
    workflow_slug: str,
    assumptions: list[str],
    filters: dict[str, Any],
    denominator_policy: str,
    sheet_aliases: dict[str, str],
    artifact_paths: list[Path],
    row_counts: dict[str, int],
    dropped_row_counts: dict[str, int],
    warnings: list[str],
    qa_checks: dict[str, bool],
    overlap_summary: dict[str, int] | None = None,
    percent_consistency: dict[str, bool] | None = None,
    missingness_summary: dict[str, int] | None = None,
    schema_validation_failures: list[dict[str, Any]] | None = None,
    notes: list[str] | None = None,
    runs_root: Path | None = None,
    schema_version: str = SCHEMA_VERSION,
) -> RunArtifacts:
    project_root = project_root.resolve()
    runs_dir = (runs_root or (project_root / "workflow_library" / "runs")).resolve()
    git_hash = git_hash_or_nogit(project_root)
    now_utc = datetime.now(timezone.utc)
    run_id = generate_run_id(workflow_slug=workflow_slug, git_hash=git_hash, now_utc=now_utc)
    run_dir = runs_dir / run_id
    run_dir.mkdir(parents=True, exist_ok=True)

    software_versions = collect_software_versions()
    environment_path = _write_environment_file(run_dir, run_id, workflow_slug, software_versions)

    artifact_records = [_copy_artifact_to_run(path, run_dir) for path in artifact_paths if path.exists()]

    manifest = RunManifestModel(
        run_id=run_id,
        workflow_slug=workflow_slug,
        created_at_utc=now_utc,
        project_root=str(project_root),
        git_hash=git_hash,
        assumptions=assumptions,
        filters=filters,
        schema_version=schema_version,
        denominator_policy=denominator_policy,
        sheet_aliases=sheet_aliases,
        artifact_records=artifact_records,
        row_counts={k: int(v) for k, v in row_counts.items()},
        dropped_row_counts={k: int(v) for k, v in dropped_row_counts.items()},
        warnings=warnings,
        software_versions=software_versions,
    )
    manifest_path = run_dir / "manifest.json"
    manifest_path.write_text(
        json.dumps(manifest.model_dump(mode="json"), indent=2, ensure_ascii=True),
        encoding="utf-8",
    )

    qa = QAReportModel(
        run_id=run_id,
        checks=qa_checks,
        overlap_summary=overlap_summary or {},
        percent_consistency=percent_consistency or {},
        missingness_summary=missingness_summary or {},
        schema_validation_failures=schema_validation_failures or [],
        notes=notes or [],
    )
    qa_report_path = run_dir / "qa_report.json"
    qa_report_path.write_text(
        json.dumps(qa.model_dump(mode="json"), indent=2, ensure_ascii=True),
        encoding="utf-8",
    )

    run_index_path = runs_dir / "run_index.csv"
    _append_run_index(
        run_index_path,
        {
            "run_id": run_id,
            "workflow_slug": workflow_slug,
            "created_at_utc": now_utc.isoformat(),
            "manifest_path": str(manifest_path.resolve()),
            "qa_report_path": str(qa_report_path.resolve()),
        },
    )

    return RunArtifacts(
        run_id=run_id,
        run_dir=run_dir,
        manifest_path=manifest_path,
        qa_report_path=qa_report_path,
        environment_path=environment_path,
        run_index_path=run_index_path,
    )
