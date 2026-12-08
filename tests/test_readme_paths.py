"""Every committed file the README names must exist: a result that is cited but was never committed is
not evidence. Paths under build/ are left out, because build/ is not committed."""

import glob
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COMMITTED = ("results", "cells", "libs", "requests", "report", "ai", "src", "tests", "scripts", "docker")
EXAMPLE = {"<name>": "*nand2_1", "<design>": "cpu8", "<cell>": "dd2_gc1__nand2_1", "<library>": "reduced",
           "<script>": "A", "<request>": "nand2_1"}


def named_paths(text: str) -> list[str]:
    return sorted(set(re.findall(rf"`((?:{'|'.join(COMMITTED)})/[^`\s]*)`", text)))


def exists(path: str) -> bool:
    for placeholder, value in EXAMPLE.items():
        path = path.replace(placeholder, value)
    pattern = re.sub(r"<[^>]*>|\{[^}]*\}|\.\.\.", "*", path)
    return bool(glob.glob(str(ROOT / pattern)))


def test_readme_names_only_files_that_exist():
    missing = [p for p in named_paths((ROOT / "README.md").read_text()) if not exists(p)]
    assert not missing, f"README.md names files that are not in the repository: {missing}"


def test_the_check_sees_a_missing_file():
    assert named_paths("see `results/table1.csv` and `results/no_such_file.csv`, not `build/x.log`") == [
        "results/no_such_file.csv", "results/table1.csv"]
    assert exists("results/table1.csv") and not exists("results/no_such_file.csv")
