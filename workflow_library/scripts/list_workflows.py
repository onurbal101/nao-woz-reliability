#!/usr/bin/env python3
from __future__ import annotations

import csv
from pathlib import Path


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    index_path = root / 'workflow_index.csv'

    if not index_path.exists():
        print(f'Missing: {index_path}')
        return 1

    with index_path.open('r', encoding='utf-8', newline='') as f:
        reader = csv.DictReader(f)
        rows = list(reader)

    if not rows:
        print('No workflows registered.')
        return 0

    print('Registered workflows:')
    for row in rows:
        print(
            f"- {row['workflow_slug']}: {row['title']} "
            f"(status={row['status']}, last_run={row['last_run_date']})"
        )
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
