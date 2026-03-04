# Manuscript Artifact Map

Use this table to map manuscript results to code and reproducible artifacts. Fill manuscript IDs before submission.

| Manuscript Result ID | Description | Source Notebook / Module | Input Artifacts | Output Artifacts | Run ID | Checksum Reference |
|---|---|---|---|---|---|---|
| FIG_01 | Reliability overview figure/table | `v1_reliability_check.ipynb` | `Busra_V1/*.xlsx`, `Zeynep_V1/*.xlsx` | `v1_reliability_report.md`, `coding_disagreements_grouped.xlsx` | `20260304_123028_reliability-v1_nogit` | `workflow_library/runs/20260304_123028_reliability-v1_nogit/manifest.json` |
| TAB_01 | Frequency counts and percentages | `frequency_analysis_clean.ipynb` | `Busra_V1/*.xlsx`, `Zeynep_V1/*.xlsx` | `frequency_tables_current.xlsx` | `20260304_122949_frequency-analysis_nogit` | `workflow_library/runs/20260304_122949_frequency-analysis_nogit/manifest.json` |
| TAB_02 | Frequency with demographics | `frequency_with_demographics.ipynb` | `frequency_tables_current.xlsx`, `Question Task Demographic Data - Aggregated.xlsx` | `frequency_tables_current_with_demographics.xlsx` | `20260304_123001_frequency-with-demographics_nogit` | `workflow_library/runs/20260304_123001_frequency-with-demographics_nogit/manifest.json` |
| TAB_03 | Demographic descriptive summary | `demographics_descriptive_summary.ipynb` | `Question Task Demographic Data - Aggregated.xlsx` | `Question Task Demographic Data - Summary Tables.xlsx` | `20260304_123036_demographics-summary_nogit` | `workflow_library/runs/20260304_123036_demographics-summary_nogit/manifest.json` |
| APP_01 | Public release package metadata | `scripts/make_public_release.py` | Canonical outputs above | `release/public/manifest_public.json`, `release/public/qa_public.json` | `public-release-2026-03-04T12:30:44Z` | `release/public/checksums_sha256.txt` |
