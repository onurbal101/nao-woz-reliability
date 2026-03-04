# Publication Release Workflow (GitHub + OSF)

## 1. Versioning
- Use semantic version tags: `vX.Y.Z`.
- Every release must correspond to a reproducible run set and validated public bundle.

## 2. Pre-release Checklist
1. Run full pipelines:
   - `./run_all_publication_pipelines.sh`
2. Build and validate public bundle:
   - `uv run python scripts/make_public_release.py --mode build`
   - `uv run python scripts/make_public_release.py --mode check`
3. Confirm `docs/ARTIFACT_MAP.md` entries are updated with run IDs.

## 3. GitHub Release
- Create a release tag with changelog notes referencing run IDs.
- Attach or link:
  - `release/public/manifest_public.json`
  - `release/public/qa_public.json`
  - `release/public/checksums_sha256.txt`

## 4. OSF Structure
- Component 1 (Open): code, docs, synthetic data, release metadata.
- Component 2 (Restricted): access protocol and ethics constraints (no restricted raw files published).

## 5. Manuscript Linking
Include in manuscript:
- GitHub repository URL and version tag.
- DOI (if archived via Zenodo or equivalent).
- OSF project/component links.
- Data and code availability statements from `docs/`.
