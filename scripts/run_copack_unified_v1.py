"""Entry point for the frozen CAPRA-CoPack V1 validation and experiment ledger."""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))

from capra.copack_unified.experiments import main


if __name__ == '__main__':
    raise SystemExit(main())
