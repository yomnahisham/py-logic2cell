"""The largest relative errors of the timing validation (results/char_validation_entries.csv), in absolute
terms: a delay that is a few picoseconds in HD's table gives a large percentage for a small difference.

    python -m src.cell.char_outliers      -> results/char_validation_outliers.txt
    exit 1 if the largest relative error is not a near-zero reference

A delay table's entry at a slow input ramp and a small load can be close to zero, or negative: the output
crosses 50% while the input is still near its own 50% point. The error of such an entry is better read
against the input transition it was measured with. An entry is called a near-zero reference when HD's
value is under SMALL of the input transition and the difference is under CLOSE of it (near_zero()).
"""

from __future__ import annotations

import csv
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ENTRIES = ROOT / "results/char_validation_entries.csv"
OUT = ROOT / "results/char_validation_outliers.txt"
LARGE = 20.0        # % relative error above which an entry is listed
SMALL = 0.05        # HD's delay as a fraction of the input transition
CLOSE = 0.02        # the difference as a fraction of the input transition


def near_zero(row: dict) -> bool:
    """A delay entry whose reference is small against the input transition, and whose error is too."""
    slew, hd, ours = float(row["slew_ns"]), float(row["hd"]), float(row["ours"])
    return row["table"].startswith("cell_") and abs(hd) < SMALL * slew and abs(ours - hd) < CLOSE * slew


def main() -> int:
    with ENTRIES.open() as f:
        rows = list(csv.DictReader(f))
    large = sorted((r for r in rows if abs(float(r["error_pct"])) > LARGE), key=lambda r: -abs(float(r["error_pct"])))
    delays = [abs(float(r["ours"]) - float(r["hd"])) * 1000 for r in rows if r["table"].startswith("cell_")]
    slews = [abs(float(r["ours"]) - float(r["hd"])) * 1000 for r in rows if not r["table"].startswith("cell_")]
    lines = [f"Entries of the timing validation with a relative error above {LARGE:g}% ({ENTRIES.relative_to(ROOT)}): "
             f"{len(large)} of {len(rows)}",
             f"near-zero reference: a delay whose HD value is under {SMALL:.0%} of the input transition, with a difference "
             f"under {CLOSE:.0%} of it", "",
             f"{'cell':8s} {'pin':3s} {'table':16s} {'slew ns':>9s} {'load pF':>11s} {'ours ps':>8s} {'HD ps':>7s} {'error':>8s} "
             f"{'diff ps':>8s} {'diff/slew':>9s}  near-zero reference"]
    for r in large:
        ours, hd, slew = float(r["ours"]) * 1000, float(r["hd"]) * 1000, float(r["slew_ns"]) * 1000
        lines.append(f"{r['cell']:8s} {r['pin']:3s} {r['table']:16s} {float(r['slew_ns']):9.4f} {float(r['load_pf']):11.6f} "
                     f"{ours:8.1f} {hd:7.1f} {float(r['error_pct']):+7.1f}% {ours - hd:+8.1f} {(ours - hd) / slew:+9.2%}  "
                     f"{'yes' if near_zero(r) else 'no'}")
    light = sum(float(r["load_pf"]) < 0.0015 for r in large)
    lines += ["", f"of these, near-zero references: {sum(near_zero(r) for r in large)}; at a load under 1.5 fF (the two "
              f"smallest of a table): {light} of {len(large)}",
              f"absolute difference over all {len(delays)} delay entries: median {statistics.median(delays):.1f} ps, largest "
              f"{max(delays):.1f} ps; over all {len(slews)} transition entries: median {statistics.median(slews):.1f} ps, "
              f"largest {max(slews):.1f} ps"]
    top = large[0]
    ok = near_zero(top)
    lines += ["", f"largest relative error ({float(top['error_pct']):+.1f}% at {top['cell']} {top['pin']} {top['table']}, slew "
              f"{top['slew_ns']} ns, load {top['load_pf']} pF) is a near-zero reference: {'PASS' if ok else 'FAIL'}"]
    OUT.write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
