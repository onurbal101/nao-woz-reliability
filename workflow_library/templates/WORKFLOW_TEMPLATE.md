# WORKFLOW: <title>

## Identity
- Workflow slug: `<workflow-slug>`
- Owner: `<name>`
- Status: `active|archived|draft`
- Last updated: `<YYYY-MM-DD>`

## Purpose
- What this workflow answers.
- What output artifacts it must generate.

## Inputs
- Raw data paths:
- Required sheets/columns:
- Inclusion/exclusion filters:

## Assumptions
1. <assumption>
2. <assumption>

## Method Summary
1. Load and normalize data.
2. Apply filters and integrity checks.
3. Compute metrics/tables.
4. Export outputs.

## Implementation
- Primary notebook/script:
- Key helper notebooks/scripts:
- Environment/dependencies:

## Run Steps
1. Open notebook/script.
2. Set config block for current dataset.
3. Run top-to-bottom.
4. Validate expected outputs exist.

## Outputs
- Main output files:
- Secondary outputs:

## Validation Checklist
- [ ] Row counts look plausible.
- [ ] No key matching duplicates.
- [ ] Metrics/tables regenerate without errors.
- [ ] Output files timestamp updated.

## Changes Since Last Run
- <what changed>

## Reuse Notes
- What to change first for the next project.
