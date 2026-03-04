# WORKFLOW: Frequency With Demographics

## Identity
- Workflow slug: `frequency-with-demographics`
- Status: `active`
- Last updated: `2026-02-27`

## Primary Notebook
- `/Users/onurbal101/Downloads/20_Projects/NAO_WoZ/Reliability/frequency_with_demographics.ipynb`

## Input and Output
- Inputs:
  - `/Users/onurbal101/Downloads/20_Projects/NAO_WoZ/Reliability/frequency_tables_current.xlsx`
  - `/Users/onurbal101/Downloads/20_Projects/NAO_WoZ/Reliability/Question Task Demographic Data - Aggregated.xlsx`
- Output:
  - `/Users/onurbal101/Downloads/20_Projects/NAO_WoZ/Reliability/frequency_tables_current_with_demographics.xlsx`

## Contract
- Match participant IDs from session identifiers.
- Use `participants with demographic i` as primary and `all participants` as fallback.
- Keep original frequency workbook sheet names and order.

## Audit Trail
- Writes run metadata to:
  - `/Users/onurbal101/Downloads/20_Projects/NAO_WoZ/Reliability/workflow_library/runs/<run_id>/manifest.json`
  - `/Users/onurbal101/Downloads/20_Projects/NAO_WoZ/Reliability/workflow_library/runs/<run_id>/qa_report.json`
