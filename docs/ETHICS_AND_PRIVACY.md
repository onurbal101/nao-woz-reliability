# Ethics and Privacy

## Principles
- Minimize identifiability in public outputs.
- Keep raw sensitive data in restricted channels only.
- Preserve analytic transparency through manifests and QA reports.

## Public Release Constraints
Public release artifacts must not contain:
- Direct identifiers (name, birth date, contact details).
- Raw transcript text.
- Sensitive free-text demographic responses that can elevate re-identification risk.

## Enforcement
Privacy checks are enforced by:
- `analysis_core/public_release.py`
- `scripts/make_public_release.py --mode check`

Failures block release packaging.
