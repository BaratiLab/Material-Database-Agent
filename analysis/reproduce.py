"""Reproduce the published comparison tables and, optionally, the paired figures."""

import argparse
import subprocess
import sys
from pathlib import Path

from study_io import ROOT


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "build",
                        help="directory for generated tables and figures (default: build/)")
    parser.add_argument("--figures", action="store_true",
                        help="also generate both paired-property PDFs (requires Matplotlib)")
    args = parser.parse_args()
    scripts = ["replay.py", "replay_shared.py", "replay_historical.py", "replay_historical_audit.py"]
    if args.figures:
        scripts.append("plot_historical_pairs.py")
    output = args.output.resolve()
    for name in scripts:
        subprocess.run([sys.executable, str(ROOT / "analysis" / name), "--output", str(output)], check=True)
    print(f"Results written to {output}")


if __name__ == "__main__":
    main()
