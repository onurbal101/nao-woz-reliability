# WORKFLOW: Frequency Analysis Current

## Identity
- Workflow slug: `frequency-analysis`
- Owner: `onurbal101`
- Status: `active`
- Last updated: `2026-02-27`

## Purpose
- Generate canonical frequency tables from V1 coder files.
- Preserve legacy output interfaces and add elicitation-aware stratification.
- Emit reproducible run manifests and QA reports for publication traceability.

## Active vs Legacy Notebook Map
- Active:
  - `/Users/onurbal101/Downloads/20_Projects/NAO_WoZ/Reliability/frequency_analysis_clean.ipynb`
- Legacy (frozen, not in active execution):
  - `/Users/onurbal101/Downloads/20_Projects/NAO_WoZ/Reliability/legacy/frequency_analysis.ipynb`
  - `/Users/onurbal101/Downloads/20_Projects/NAO_WoZ/Reliability/legacy/analysis.ipynb`
  - `/Users/onurbal101/Downloads/20_Projects/NAO_WoZ/Reliability/legacy/tables.ipynb`
  - `/Users/onurbal101/Downloads/20_Projects/NAO_WoZ/Reliability/legacy/wide_analysis.ipynb`
  - `/Users/onurbal101/Downloads/20_Projects/NAO_WoZ/Reliability/legacy/reliability.ipynb`

## Inputs
- Data root:
  - `/Users/onurbal101/Downloads/20_Projects/NAO_WoZ/Reliability`
- Included groups:
  - `Busra_V1`, `Zeynep_V1`
- Overlap preference default:
  - `busra`
- Filter defaults:
  - `condition in {informative, non-informative}`
  - `Speaker == CHI`
  - non-empty `item`

## Locked Assumptions
1. Primary denominator is line-based for utterance percentages.
2. `if_fact` canonical values are `elicited` and `not elicited`; missing remains NA.
3. Category drift for canonical variables fails validation unless explicitly relaxed.
4. Overlap sessions are resolved by preferred coder before analysis.

## Sheet Alias Contract (Logical -> Physical)
| Logical Sheet | Physical Sheet |
|---|---|
| `count_session` | `count_session` |
| `count_session_condition` | `count_session_condition` |
| `count_session_condition_item` | `count_session_condition_item` |
| `percent_session` | `percent_session` |
| `percent_session_condition` | `percent_session_condition` |
| `percent_session_condition_item` | `percent_session_condition_item` |
| `count_percent_session` | `count_percent_session` |
| `count_percent_session_condition` | `count_percent_session_condition` |
| `count_percent_sess_cond_item` | `count_percent_sess_cond_item` |
| `count_session_if_fact` | `count_session_if_fact` |
| `count_session_condition_if_fact` | `count_session_condition_if_fact` |
| `count_session_cond_item_if_fact` | `count_session_cond_item_if_fact` |
| `percent_session_if_fact` | `percent_session_if_fact` |
| `percent_session_condition_if_fact` | `percent_sess_cond_if_fact` |
| `percent_session_cond_item_if_fact` | `percent_sess_cond_item_if` |
| `count_percent_session_if_fact` | `count_percent_session_if_fact` |
| `count_percent_session_condition_if_fact` | `count_pct_sess_cond_if_fact` |
| `count_percent_sess_cond_item_if_fact` | `count_pct_sess_cond_item_if` |
| `summary_stats` | `summary_stats` |

## Outputs
- Canonical output:
  - `/Users/onurbal101/Downloads/20_Projects/NAO_WoZ/Reliability/frequency_tables_current.xlsx`
- Run registry:
  - `/Users/onurbal101/Downloads/20_Projects/NAO_WoZ/Reliability/workflow_library/runs/run_index.csv`
- Run-scoped artifacts:
  - `/Users/onurbal101/Downloads/20_Projects/NAO_WoZ/Reliability/workflow_library/runs/<run_id>/manifest.json`
  - `/Users/onurbal101/Downloads/20_Projects/NAO_WoZ/Reliability/workflow_library/runs/<run_id>/qa_report.json`
  - `/Users/onurbal101/Downloads/20_Projects/NAO_WoZ/Reliability/workflow_library/runs/<run_id>/environment.txt`
  - Hash-suffixed immutable copies of output artifacts

## Required Manifest Fields
- `run_id`, `workflow_slug`, `created_at_utc`, `project_root`, `git_hash`
- `assumptions`, `filters`, `schema_version`, `denominator_policy`
- `sheet_aliases`, `artifact_records`
- `row_counts`, `dropped_row_counts`, `warnings`, `software_versions`

## Required QA Checks
- overlap handling:
  - no overlap remains after preferred-coder resolution
- consistency:
  - percent tables recompute from count tables
- contracts:
  - legacy sheet set present
  - elicitation-aware sheet set present
- schema:
  - input schema failures reported
  - category drift reported and blocked by default
- missingness:
  - `if_fact` and `fact_id` missingness captured

## Publication Run Checklist
- [ ] Run notebook top-to-bottom with no execution errors.
- [ ] Confirm output workbook regenerated at canonical path.
- [ ] Confirm manifest, QA report, and environment files generated in run folder.
- [ ] Confirm `run_index.csv` appended with current run.
- [ ] Confirm artifact hashes are present in manifest.
- [ ] Confirm denominator policy in notebook/manifest matches line-based contract.
- [ ] Run `uv run python scripts/make_public_release.py --mode build`.
- [ ] Run `uv run python scripts/make_public_release.py --mode check`.
