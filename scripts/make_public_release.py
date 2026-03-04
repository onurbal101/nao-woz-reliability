#!/usr/bin/env python3
from __future__ import annotations

import argparse
from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build or validate the public release bundle.")
    parser.add_argument(
        "--mode",
        choices=("build", "check"),
        required=True,
        help="build: generate release/public artifacts; check: validate existing artifacts",
    )
    parser.add_argument(
        "--project-root",
        type=Path,
        default=Path("."),
        help="Project root directory (default: current directory).",
    )
    return parser.parse_args()


def main() -> int:
    from analysis_core.public_release import build_public_release, check_public_release

    args = parse_args()
    root = args.project_root.resolve()

    if args.mode == "build":
        result = build_public_release(root)
        print(f"Public release built at: {result.release_dir}")
    else:
        result = check_public_release(root)
        print(f"Public release check passed: {result.release_dir}")

    print(f"Manifest: {result.manifest_path}")
    print(f"QA report: {result.qa_report_path}")
    print(f"Checksums: {result.checksums_path}")
    print(f"Artifact count: {len(result.artifacts)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
