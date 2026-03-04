# WORKFLOW: V1 Reliability Check

## Identity
- Workflow slug: `reliability-v1`
- Owner: `onurbal101`
- Status: `active`
- Last updated: `2026-02-27`

## Purpose
- Compute inter-rater reliability for V1 annotations.
- Export disagreement workbook and markdown report.
- Emit reproducible run manifests and QA reports.

## Active vs Legacy Notebook Map
- Active:
  - `/Users/onurbal101/Downloads/20_Projects/NAO_WoZ/Reliability/v1_reliability_check.ipynb`
- Legacy (frozen, not in active execution):
  - `/Users/onurbal101/Downloads/20_Projects/NAO_WoZ/Reliability/legacy/reliability.ipynb`

## Inputs
- Coder roots:
  - `/Users/onurbal101/Downloads/20_Projects/NAO_WoZ/Reliability/Busra_V1`
  - `/Users/onurbal101/Downloads/20_Projects/NAO_WoZ/Reliability/Zeynep_V1`
- Required filters:
  - `condition in {informative, non-informative}`
  - `Speaker == CHI`
  - non-empty `item`
- Canonical categories:
  - `if_fact`: `elicited`, `not elicited`
  - `linguistic_type`: `question`, `statement`
  - `question_target`: `fact`, `label`, `explanation`, `robot-related`, `non-information`

## Locked Assumptions
1. Pairing key is unique after filtering.
2. Agreement and kappa are complete-case metrics.
3. Missingness sensitivity is mandatory (`one-sided` and `both missing`).
4. Category drift is rejected unless explicitly relaxed.

## Outputs
- Canonical outputs:
  - `/Users/onurbal101/Downloads/20_Projects/NAO_WoZ/Reliability/v1_reliability_report.md`
  - `/Users/onurbal101/Downloads/20_Projects/NAO_WoZ/Reliability/coding_disagreements_grouped.xlsx`
- Run registry:
  - `/Users/onurbal101/Downloads/20_Projects/NAO_WoZ/Reliability/workflow_library/runs/run_index.csv`
- Run-scoped artifacts:
  - `/Users/onurbal101/Downloads/20_Projects/NAO_WoZ/Reliability/workflow_library/runs/<run_id>/manifest.json`
  - `/Users/onurbal101/Downloads/20_Projects/NAO_WoZ/Reliability/workflow_library/runs/<run_id>/qa_report.json`
  - `/Users/onurbal101/Downloads/20_Projects/NAO_WoZ/Reliability/workflow_library/runs/<run_id>/environment.txt`
  - Hash-suffixed immutable copies of report/workbook artifacts

## Required Manifest Fields
- `run_id`, `workflow_slug`, `created_at_utc`, `project_root`, `git_hash`
- `assumptions`, `filters`, `schema_version`, `denominator_policy`
- `sheet_aliases`, `artifact_records`
- `row_counts`, `dropped_row_counts`, `warnings`, `software_versions`

## Required QA Checks
- key integrity:
  - duplicate key rows are zero for each coder after filtering
- output integrity:
  - markdown summary line matches paired/disagreement totals
  - grouped disagreement workbook total rows equals disagreement row count
- schema integrity:
  - row-level schema failures reported
  - category drift reported and blocked by default
- sensitivity visibility:
  - one-sided missing and both-missing totals captured

## Publication Run Checklist
- [ ] Run notebook top-to-bottom with no execution errors.
- [ ] Confirm both canonical outputs are regenerated.
- [ ] Confirm manifest, QA report, and environment files generated in run folder.
- [ ] Confirm `run_index.csv` appended with current run.
- [ ] Confirm artifact hashes are present in manifest.
- [ ] Confirm disagreement summary line equals grouped export totals.
- [ ] Run `uv run python scripts/make_public_release.py --mode build`.
- [ ] Run `uv run python scripts/make_public_release.py --mode check`.
