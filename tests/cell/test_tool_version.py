"""The version stamp written into every response: the commit, marked when the code is not that commit."""

import subprocess
from types import SimpleNamespace

from src.cell import build


def fake_git(sha: str, status: str):
    def run(cmd, **_):
        return SimpleNamespace(stdout=sha if cmd[1] == "rev-parse" else status)
    return run


def test_clean_tree_is_the_commit(monkeypatch):
    monkeypatch.setattr(subprocess, "run", fake_git("abc1234\n", ""))
    assert build.tool_version() == "git:abc1234"


def test_uncommitted_code_is_marked(monkeypatch):
    monkeypatch.setattr(subprocess, "run", fake_git("abc1234\n", " M src/cell/layout.py\n"))
    assert build.tool_version() == "git:abc1234-dirty"


def test_no_repository(monkeypatch):
    monkeypatch.setattr(subprocess, "run", fake_git("", ""))
    assert build.tool_version() == "unknown"
