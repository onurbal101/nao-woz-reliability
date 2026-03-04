# WORKFLOW: Demographic Scale Aggregation

## Identity
- Workflow slug: `demographic-scale-aggregation`
- Status: `active`
- Last updated: `2026-02-27`

## Primary Notebook
- `/Users/onurbal101/Downloads/20_Projects/NAO_WoZ/Reliability/demographic_scale_aggregation.ipynb`

## Input and Output
- Input:
  - `/Users/onurbal101/Downloads/20_Projects/NAO_WoZ/Reliability/Question Task Demographic Data.xlsx`
- Output:
  - `/Users/onurbal101/Downloads/20_Projects/NAO_WoZ/Reliability/Question Task Demographic Data - Aggregated.xlsx`

## Contract
- Start parsing scale items at Excel column `BB`.
- Preserve sheet structure and row order.
- Append deterministic `*_sum` and `*_avg` columns.

## Audit Trail
- Writes run metadata to:
  - `/Users/onurbal101/Downloads/20_Projects/NAO_WoZ/Reliability/workflow_library/runs/<run_id>/manifest.json`
  - `/Users/onurbal101/Downloads/20_Projects/NAO_WoZ/Reliability/workflow_library/runs/<run_id>/qa_report.json`
