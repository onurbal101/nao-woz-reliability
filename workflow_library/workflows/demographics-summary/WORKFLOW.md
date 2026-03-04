# WORKFLOW: Demographics Descriptive Summary

## Identity
- Workflow slug: `demographics-summary`
- Status: `active`
- Last updated: `2026-02-27`

## Primary Notebook
- `/Users/onurbal101/Downloads/20_Projects/NAO_WoZ/Reliability/demographics_descriptive_summary.ipynb`

## Input and Output
- Input:
  - `/Users/onurbal101/Downloads/20_Projects/NAO_WoZ/Reliability/Question Task Demographic Data - Aggregated.xlsx`
- Output:
  - `/Users/onurbal101/Downloads/20_Projects/NAO_WoZ/Reliability/Question Task Demographic Data - Summary Tables.xlsx`

## Contract
- Provide numeric descriptive statistics with dispersion and normality diagnostics.
- Provide categorical breakdowns (`n`, `pct_non_missing`, `pct_total`).
- Keep simplified sheet naming (`num_all`, `cat_all`, `cat_clean_all`, etc.).

## Audit Trail
- Writes run metadata to:
  - `/Users/onurbal101/Downloads/20_Projects/NAO_WoZ/Reliability/workflow_library/runs/<run_id>/manifest.json`
  - `/Users/onurbal101/Downloads/20_Projects/NAO_WoZ/Reliability/workflow_library/runs/<run_id>/qa_report.json`
