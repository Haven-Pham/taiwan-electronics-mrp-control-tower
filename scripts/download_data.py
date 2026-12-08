"""Download the official MOEA CSV snapshots into data/raw/."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from mrp_tower.sources import download_all


def main() -> int:
    failures = download_all(ROOT / "data" / "raw")
    if failures:
        print(f"\nCompleted with {len(failures)} failure(s): {failures}", file=sys.stderr)
        return 1
    print("\nAll 4 MOEA datasets downloaded cleanly.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
