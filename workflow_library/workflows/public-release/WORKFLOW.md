# WORKFLOW: Public Release Build and Privacy Check

## Identity
- Workflow slug: `public-release`
- Status: `active`
- Last updated: `2026-03-04`

## Primary Entry Point
- `/Users/onurbal101/Downloads/20_Projects/NAO_WoZ/Reliability/scripts/make_public_release.py`

## Commands
```bash
uv run python scripts/make_public_release.py --mode build
uv run python scripts/make_public_release.py --mode check
```

## Inputs
- `/Users/onurbal101/Downloads/20_Projects/NAO_WoZ/Reliability/frequency_tables_current.xlsx`
- `/Users/onurbal101/Downloads/20_Projects/NAO_WoZ/Reliability/Question Task Demographic Data - Summary Tables.xlsx`
- `/Users/onurbal101/Downloads/20_Projects/NAO_WoZ/Reliability/v1_reliability_report.md`
- Synthetic demo files under `data_public/synthetic/`

## Outputs
- `/Users/onurbal101/Downloads/20_Projects/NAO_WoZ/Reliability/release/public/manifest_public.json`
- `/Users/onurbal101/Downloads/20_Projects/NAO_WoZ/Reliability/release/public/qa_public.json`
- `/Users/onurbal101/Downloads/20_Projects/NAO_WoZ/Reliability/release/public/checksums_sha256.txt`

## Policy and Checks
- No direct identifiers or raw transcript text in public release artifacts.
- Workbook and markdown outputs are scanned for prohibited columns/terms.
- Checksum integrity is verified against manifest and checksum registry.
