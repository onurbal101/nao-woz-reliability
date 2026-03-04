# NAO WoZ Reliability and Frequency Pipelines

## Project Purpose and Research Context
This repository contains the analysis pipelines used for thesis and publication outputs in a NAO Wizard-of-Oz study. The codebase is designed for cross-disciplinary peer review in social science and computer science, with an explicit focus on reproducibility and auditability.

The active workflows produce:
- Inter-rater reliability reports and grouped disagreement tables.
- Frequency tables (including elicitation-aware stratifications).
- Demographic aggregation and descriptive summaries.
- Frequency tables enriched with demographics.

## Quickstart
### 1. Install environment with `uv`
```bash
uv sync --frozen
```

### 2. Run tests
```bash
uv run pytest -q tests
```

### 3. Run all publication pipelines
```bash
./run_all_publication_pipelines.sh
```

### 4. Build and check the public release bundle
```bash
uv run python scripts/make_public_release.py --mode build
uv run python scripts/make_public_release.py --mode check
```

## Docker Reproducibility
Build and run in a containerized environment:
```bash
docker build -t nao-woz-reliability:latest .
docker run --rm -it nao-woz-reliability:latest
```

## CI Status
GitHub Actions workflow definition:
- `.github/workflows/ci.yml`

The CI workflow runs tests and privacy checks by default, and executes full notebook pipelines only when required restricted source files are available.

## Data Access Policy
This repository follows a tiered Open + Restricted model:
- `data_public/`: public-safe artifacts, synthetic examples, and release metadata.
- `data_restricted/`: access protocol documentation for restricted data (no raw restricted data is publicly distributed).

Raw transcript text and direct identifiers are excluded from the public release bundle by policy and enforced by automated checks.

See:
- `docs/DATA_AVAILABILITY.md`
- `docs/ETHICS_AND_PRIVACY.md`
- `docs/ANONYMIZATION_PROTOCOL.md`

## Reproducibility and Audit Trail
Each workflow run generates machine-readable artifacts under `workflow_library/runs/`:
- `manifest.json`
- `qa_report.json`
- `environment.txt`

`workflow_library/runs/run_index.csv` tracks the run history and connects output artifacts to run IDs.

## Citation and Licensing
- Code license: MIT (`LICENSE`).
- Non-code research materials: CC BY 4.0 (`LICENSE-CC-BY-4.0.md`).
- Citation metadata: `CITATION.cff`.

## Contact and Issue Reporting
For reproducibility issues, open a GitHub issue with:
1. OS, Python version, and execution command.
2. Run ID (if available).
3. Error trace and affected artifact path.

For restricted-data access questions, follow the process in `data_restricted/README.md`.
