#!/usr/bin/env python3
from __future__ import annotations

from datetime import date
from pathlib import Path
import re
import sys


def slugify(text: str) -> str:
    slug = re.sub(r'[^a-z0-9]+', '-', text.lower()).strip('-')
    return slug or 'workflow'


def main() -> int:
    if len(sys.argv) < 2:
        print('Usage: new_workflow.py "Workflow Title" [owner]')
        return 1

    title = sys.argv[1].strip()
    owner = sys.argv[2].strip() if len(sys.argv) >= 3 else 'onurbal101'

    root = Path(__file__).resolve().parents[1]
    workflows_dir = root / 'workflows'
    slug = slugify(title)
    workflow_dir = workflows_dir / slug

    if workflow_dir.exists():
        print(f'Workflow already exists: {workflow_dir}')
        return 1

    workflow_dir.mkdir(parents=True, exist_ok=False)
    workflow_md = workflow_dir / 'WORKFLOW.md'

    content = f'''# WORKFLOW: {title}

## Identity
- Workflow slug: `{slug}`
- Owner: `{owner}`
- Status: `draft`
- Last updated: `{date.today().isoformat()}`

## Purpose
- TODO

## Inputs
- TODO

## Assumptions
1. TODO

## Method Summary
1. TODO

## Implementation
- Primary notebook/script: TODO

## Run Steps
1. TODO

## Outputs
- TODO

## Validation Checklist
- [ ] TODO

## Changes Since Last Run
- TODO

## Reuse Notes
- TODO
'''

    workflow_md.write_text(content, encoding='utf-8')
    print(f'Created workflow scaffold: {workflow_md}')
    print('Remember to add a row in workflow_index.csv.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
