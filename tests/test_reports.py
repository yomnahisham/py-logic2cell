"""The two reports (src/report_build.py): the page limits of the overview, and the rule that a number in a
report is read from a file in results/, with the broken cases each check must fail on."""

import importlib.util
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("report_build", ROOT / "src/report_build.py")
build = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build)

needs_typst = pytest.mark.skipif(shutil.which("typst") is None, reason="typst is not installed")


def test_page_limits():
    assert build.within("report", 12) and build.within("ai_report", 4) and build.within("ai_report", 8)


def test_broken_report_too_long_or_too_short():
    assert not build.within("report", 13)
    assert not build.within("ai_report", 3)
    assert not build.within("ai_report", 9)


def test_sources_and_pdfs_are_committed():
    for name in build.LIMITS:
        assert (ROOT / "report" / f"{name}.typ").is_file() and (ROOT / "report" / f"{name}.pdf").is_file()


def typed_results(text: str) -> set[str]:
    """Numbers with a unit of the results that are typed in a report source, outside comments and strings
    (strings are file names and the patterns that look numbers up)."""
    text = re.sub(r'"(?:[^"\\]|\\.)*"', '""', text)
    text = re.sub(r"//[^\n]*", "", text)
    return set(re.findall(r"(?<![\w.#])\d+(?:\.\d+)?\s?(?:µm²|um2|ns|pF|mW)|(?<![\w.#])\d+\.\d+\s?%", text))


# typed on purpose: they are inputs or limits, not results (the clock of the power run, a limit set before a run)
INPUTS = {"10 ns", "0.5%"}


def test_sources_hold_no_typed_result():
    for name in build.LIMITS:
        typed = typed_results((ROOT / "report" / f"{name}.typ").read_text()) - INPUTS
        assert not typed, (name, sorted(typed))


def test_broken_source_with_a_typed_result():
    assert typed_results("The total drops by 0.32% to 85971.2 µm², at 4.2 ns.") == {"0.32%", "85971.2 µm²", "4.2 ns"}
    assert not typed_results('#grab("/results/x.txt", "by ([\\\\d.]+)%") // was 0.32%')


@needs_typst
def test_reports_build_from_results_within_the_limits():
    assert build.main(check=True) == 0


@needs_typst
def test_broken_sentence_quoting_what_a_file_no_longer_holds(tmp_path):
    """A report that quotes a number its file does not hold must not build."""
    work = ROOT / "build" / "tests" / "report"
    work.mkdir(parents=True, exist_ok=True)
    good, bad = work / "good.typ", work / "bad.typ"
    good.write_text('#import "/report/lib.typ": *\n#grab("/results/table4.txt", "all 4 inputs used: (\\\\d+)")\n')
    bad.write_text('#import "/report/lib.typ": *\n#grab("/results/table4.txt", "no such line: (\\\\d+)")\n')

    def compiles(source):
        return subprocess.run(["typst", "compile", "--root", ".", str(source.relative_to(ROOT)), str(tmp_path / "out.pdf")],
                              cwd=ROOT, capture_output=True, text=True)

    assert compiles(good).returncode == 0
    failed = compiles(bad)
    assert failed.returncode != 0 and "no longer contains" in failed.stderr
