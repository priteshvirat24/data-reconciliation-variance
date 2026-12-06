"""python -m reconciliation [--tolerance 1.00] [--regenerate]"""
import argparse
from pathlib import Path

from . import data_gen, pipeline
from .validation import InputControlError

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    p = argparse.ArgumentParser(description="Trade-to-ledger reconciliation")
    p.add_argument("--data", type=Path, default=ROOT / "data")
    p.add_argument("--out", type=Path, default=ROOT / "outputs")
    p.add_argument("--tolerance", type=float, default=1.00, help="absolute amount tolerance in USD")
    p.add_argument("--regenerate", action="store_true", help="rebuild the synthetic source files")
    a = p.parse_args()
    if a.regenerate or not (a.data / "system_a_trades.csv").exists():
        data_gen.write(a.data)
    try:
        s = pipeline.run(a.data, a.out, a.tolerance)
    except InputControlError as e:
        raise SystemExit(f"STOPPED - input controls failed.\n{e}")
    print(f"System A {s['a_rows']:,} rows vs System B {s['b_rows']:,} rows -> {s['keys']:,} IDs")
    print(f"Matched {s['matched']:,} ({s['matched'] / s['keys']:.2%}); {s['breaks']} breaks; "
          f"net A-B = {s['net_diff']:,.2f}; ran in {s['seconds']}s")
    print({k: v for k, v in s["by_status"].items()})


if __name__ == "__main__":
    main()
