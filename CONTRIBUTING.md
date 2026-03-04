# Contributing Guide

## Scope
This repository supports publication-grade analysis workflows. Changes must preserve reproducibility, auditability, and privacy constraints.

## Development Setup
```bash
uv sync --frozen
```

## Required Checks Before PR
```bash
uv run pytest -q tests
uv run python scripts/make_public_release.py --mode check
```

If source files are available, also run:
```bash
./run_all_publication_pipelines.sh
```

## Coding Standards
- Keep notebooks thin; place core logic in typed modules under `analysis_core/`.
- Prefer pure, granular functions.
- Validate interfaces and outputs explicitly.
- Preserve canonical output paths unless a migration is documented.
- Never include restricted raw text or direct identifiers in public artifacts.

## Pull Request Checklist
- [ ] Tests added/updated for behavior changes.
- [ ] Backward compatibility maintained for canonical workbook/report contracts.
- [ ] Run manifests/QA outputs still generated correctly.
- [ ] Public-release privacy checks pass.
- [ ] Docs updated (`README`, workflow docs, or release docs) when interfaces change.

## Issue Reporting
Include:
1. Reproduction steps.
2. Run ID (from `workflow_library/runs/run_index.csv`), if relevant.
3. Expected vs actual behavior.
4. Stack trace and affected artifact paths.
