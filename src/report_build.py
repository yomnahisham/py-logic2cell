"""Build the two reports from their sources and check the handout's page limits (overview, section 5.3).

    python src/report_build.py            -> report/report.pdf, report/ai_report.pdf
    python src/report_build.py --check    compile to a temporary file only: do the sources still build
                                          from the files in results/, and within the limits?
    exit 1 if a report does not build or is outside its limit

Sources: report/report.typ, report/ai_report.typ and report/lib.typ, compiled with Typst
(https://typst.app, one binary, `typst` on the PATH). They hold no result typed by hand: tables are read
from the CSV files in results/, and a number in a sentence is looked up in its file by a pattern, so a
file that no longer holds what a sentence quotes stops the build (report/lib.typ).

The only value passed in is the hash of tag `final`, for the title page; it comes from git and not
from results/.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# name: (fewest pages, most pages), overview sections 4.4 and 5.3
LIMITS = {"report": (1, 12), "ai_report": (4, 8)}


def within(name: str, pages: int) -> bool:
    low, high = LIMITS[name]
    return low <= pages <= high


def final_hash() -> str:
    out = subprocess.run(["git", "rev-parse", "--short", "final^{commit}"], cwd=ROOT, text=True, capture_output=True)
    if out.returncode:
        raise SystemExit("report: tag `final` is not in this clone (git fetch --tags)")
    return out.stdout.strip()


def typst(*args: str) -> str:
    out = subprocess.run(["typst", *args], cwd=ROOT, text=True, capture_output=True)
    if out.returncode:
        raise SystemExit(f"report: typst {args[0]} failed\n{out.stderr}")
    return out.stdout


def build(name: str, pdf: Path, final: str) -> int:
    """Compile report/<name>.typ to `pdf`; the number of pages."""
    source = f"report/{name}.typ"
    common = ["--root", ".", "--input", f"final={final}"]
    typst("compile", *common, source, str(pdf))
    # the page count the document records about itself (report/lib.typ); `typst eval` from Typst 0.15,
    # `typst query` before it
    asked = subprocess.run(["typst", "eval", *common, "--in", source, "query(<pages>).first().value"],
                           cwd=ROOT, text=True, capture_output=True)
    if asked.returncode:
        return json.loads(typst("query", *common, source, "<pages>", "--field", "value", "--one"))
    return json.loads(asked.stdout)


def main(check: bool = False) -> int:
    final, ok = final_hash(), True
    with tempfile.TemporaryDirectory() as tmp:
        for name, (low, high) in LIMITS.items():
            pdf = Path(tmp) / f"{name}.pdf" if check else ROOT / "report" / f"{name}.pdf"
            pages = build(name, pdf, final)
            good = within(name, pages)
            ok &= good
            print(f"report/{name}.pdf: {pages} pages (limit {low} to {high}): {'PASS' if good else 'FAIL'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(check="--check" in sys.argv[1:]))
