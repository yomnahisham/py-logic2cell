"""The AI logs' cross-references (src/ai_log_check.py), with the broken cases the check must catch."""

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("ai_log_check", ROOT / "src/ai_log_check.py")
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)

HEAD = "| ID | Date | Who | Tool | Asked | Kept | Checked | Commit |\n|---|---|---|---|---|---|---|---|\n"
USE = HEAD + "| X-001 | 2026-11-01 | A | T | asked | kept | checked | - |\n"
MISTAKES = "| ID | Log entry | Wrong | Caught | Weaker |\n|---|---|---|---|---|\n"


def test_every_broken_reference_in_the_logs_is_listed_as_open():
    broken = check.broken_references(check.USE.read_text(), check.MISTAKES.read_text())
    listed = check.listed_open(check.OPEN.read_text())
    assert set(broken) == listed, (sorted(set(broken) - listed), sorted(listed - set(broken)))


def test_broken_mistake_citing_a_missing_entry():
    broken = check.broken_references(USE, MISTAKES + "| X-M01 | X-002 | wrong | caught | yes |\n")
    assert list(broken) == ["X-002"]
    assert not check.broken_references(USE, MISTAKES + "| X-M01 | X-001 | wrong | caught | yes |\n")


def test_broken_commit_that_is_not_in_the_repository():
    use = HEAD + "| X-001 | 2026-11-01 | A | T | asked | kept | checked | 0123456789abcdef0123 |\n"
    assert list(check.broken_references(use, MISTAKES)) == ["0123456789abcdef0123"]


def test_broken_duplicate_id_and_missing_branch():
    use = USE + "| X-001 | 2026-11-02 | A | T | again | kept on branch `no-such-branch-xyz` | checked | - |\n"
    assert set(check.broken_references(use, MISTAKES)) == {"X-001", "no-such-branch-xyz"}
