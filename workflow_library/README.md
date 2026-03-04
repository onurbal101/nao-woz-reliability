# Workflow Library

This folder is a long-term system for storing reusable analysis workflows.

## Goals
- Find workflows quickly months later.
- Keep assumptions explicit and versioned.
- Re-run analyses with minimal guesswork.
- Maintain publication-grade run provenance for peer review.

## How To Use
1. Create a workflow folder under `workflows/`.
2. Fill `WORKFLOW.md` using `templates/WORKFLOW_TEMPLATE.md`.
3. Add one row in `workflow_index.csv`.
4. Keep notebook + outputs paths updated after each run.

## Folder Structure
- `workflow_index.csv`: searchable registry.
- `templates/`: workflow and run-note templates.
- `workflows/<workflow-slug>/`: one folder per workflow.
- `scripts/new_workflow.py`: scaffolds new workflow folders.

## Maintenance Rule
After every meaningful run, update:
- `last_run_date`
- `current_output_files`
- `changes_since_last_run`

Treat this as required publication metadata for internal reproducibility.

## Public Release Integration
After pipeline runs, generate and validate the public release bundle:
```bash
uv run python scripts/make_public_release.py --mode build
uv run python scripts/make_public_release.py --mode check
```

These commands produce:
- `release/public/manifest_public.json`
- `release/public/qa_public.json`
- `release/public/checksums_sha256.txt`
