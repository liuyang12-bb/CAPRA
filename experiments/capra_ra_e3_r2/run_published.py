"""Use the original E3 archive commit when running this study from GitHub."""
import argparse
import subprocess

import matrix


E3_ARCHIVE = "9ea38ce89afd36a5f2fd22110b1c522de0abcafc"


def historical(relative):
    path = f"{E3_ARCHIVE}:{matrix.HISTORY}/{relative}"
    return subprocess.check_output(["git", "-C", str(matrix.ROOT), "show", path])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subcommands = parser.add_subparsers(dest="command", required=True)
    run = subcommands.add_parser("matrix")
    run.add_argument("--workers", type=int, default=4)
    run.add_argument("--original-only", action="store_true")
    subcommands.add_parser("verify-baseline")
    args = parser.parse_args()
    if args.command == "matrix":
        matrix.historical = historical
        matrix.main(args.workers, args.original_only)
    else:
        import verify_e3_baseline as baseline

        baseline.ARCHIVE = E3_ARCHIVE
        cells = [baseline.verify(pressure, method) for pressure in matrix.PRESSURES for method in ("P", "F", "FK")]
        matrix.dump(matrix.HERE / "historical_round_regression.json", {"status": "PASS", "cells": cells})
        print(cells, flush=True)


if __name__ == "__main__":
    main()
