from __future__ import annotations

import argparse
from pathlib import Path

from .pipeline import run_generation


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate synthetic HCMC last-mile raw data.")
    parser.add_argument(
        "--root", default=".", help="Project root containing config/ and data/ directories."
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    root = Path(args.root).resolve()
    outputs = run_generation(root)
    for name, frame in outputs.items():
        print(f"{name}: {frame.height} rows")


if __name__ == "__main__":
    main()
