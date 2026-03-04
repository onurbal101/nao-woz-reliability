# Public Data Boundary

This folder contains only public-safe artifacts.

## Included
- Synthetic/demo examples under `data_public/synthetic/`.
- Metadata documents describing data and release constraints.

## Excluded
- Raw transcripts.
- Direct identifiers (names, birth date, city-level identifiers, occupation text, contact details).
- Any restricted participant-level raw records.

## Validation
Public release generation and validation are enforced via:
```bash
uv run python scripts/make_public_release.py --mode build
uv run python scripts/make_public_release.py --mode check
```

Outputs are written to `release/public/` with manifest, QA report, and checksums.
