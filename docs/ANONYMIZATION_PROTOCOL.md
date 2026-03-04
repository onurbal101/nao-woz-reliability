# Anonymization and De-identification Protocol

## Direct Identifier Rules
The following must be removed from public release artifacts:
- Personal names (`isim`, `soyisim`, `name`).
- Birth date and explicit date-of-birth fields.
- Contact information (`email`, `phone`, `address`).
- Raw transcript text.

## High-Risk Attribute Rules
Variables and free-text fields related to city/location and occupation are excluded from public release unless aggregated to non-identifying summaries and approved in a risk review.

## Indirect Identifier Review
Before release:
1. Review combinations of demographic attributes for uniqueness risk.
2. Remove or coarsen fields that can create singling-out risk.
3. Record all exclusions in release QA output.

## Release QA Artifacts
The release process generates:
- `release/public/manifest_public.json`
- `release/public/qa_public.json`
- `release/public/checksums_sha256.txt`
