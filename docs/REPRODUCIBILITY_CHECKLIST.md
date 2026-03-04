# Reproducibility Checklist

## Environment Setup
- [ ] Python 3.12 installed.
- [ ] `uv` installed.
- [ ] Dependencies synced with lockfile: `uv sync --frozen --all-groups`.

## Data Access Preconditions
- [ ] Required restricted files are available locally (if running full private pipeline).
- [ ] Public release policy understood (no direct identifiers/raw transcript text).

## Full Rerun Sequence
```bash
./run_all_publication_pipelines.sh
uv run python scripts/make_public_release.py --mode build
uv run python scripts/make_public_release.py --mode check
```

## Expected Outputs
- [ ] `frequency_tables_current.xlsx`
- [ ] `frequency_tables_current_with_demographics.xlsx`
- [ ] `coding_disagreements_grouped.xlsx`
- [ ] `v1_reliability_report.md`
- [ ] `Question Task Demographic Data - Aggregated.xlsx`
- [ ] `Question Task Demographic Data - Summary Tables.xlsx`
- [ ] `release/public/manifest_public.json`
- [ ] `release/public/qa_public.json`
- [ ] `release/public/checksums_sha256.txt`

## Validation Signatures
- [ ] New run IDs appended in `workflow_library/runs/run_index.csv`.
- [ ] Run manifests include artifact hashes.
- [ ] Public release check reports no privacy violations.
