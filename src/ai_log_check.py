"""Cross-references of the AI logs (overview, Appendix B): every entry, commit and branch one log cites
must exist.

    python src/ai_log_check.py            -> results/ai_log_check.txt, results/ai_commit_audit.csv
    python src/ai_log_check.py --check    the same check, nothing written (make test)
    exit 1 on a broken reference that is not listed as open

The two result files are a snapshot: they cannot include the commit that adds them, so the report names
the commit it was made at.

Checked:
  ids        unique in ai/use_log.md and in ai/mistakes_log.md;
  entries    every use-log entry a mistakes-log row names in its "Log entry" column exists;
  commits    every commit hash in the use log's Commit column is a commit of this repository;
  branches   every branch a log names (branch `name`) exists here or on a remote.
A reference that cannot be repaired by anyone but its author is listed in ai/open_references.md with what
is missing. The check passes only when every broken reference is listed there, and fails when one that is
listed is no longer broken, so the list cannot go stale.

The audit lists every commit, whether it carries an AI trailer (AGENTS.md: `AI-assisted: <tool>/<model>`;
a Copilot co-author line counts) and which use-log entries cite it. History is not rewritten: a commit
without a trailer is explained by the log entry that cites it, or it is counted as unexplained.
"""

from __future__ import annotations

import csv
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
USE, MISTAKES, OPEN = ROOT / "ai/use_log.md", ROOT / "ai/mistakes_log.md", ROOT / "ai/open_references.md"
OUT, AUDIT = ROOT / "results/ai_log_check.txt", ROOT / "results/ai_commit_audit.csv"
ID = r"[A-Z][A-Z0-9]*-M?\d+"
HASH = r"\b[0-9a-f]{7,40}\b"


def rows(text: str) -> list[list[str]]:
    """The cells of every table row that starts with an entry id."""
    return [[c.strip() for c in line.strip().strip("|").split("|")]
            for line in text.splitlines() if re.match(rf"\| {ID} \|", line)]


def git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=ROOT, text=True, capture_output=True)


def is_commit(sha: str) -> bool:
    return git("cat-file", "-e", f"{sha}^{{commit}}").returncode == 0


def branch_exists(name: str) -> bool:
    return bool(git("branch", "-a", "--list", name, f"*/{name}").stdout.strip())


def broken_references(use: str, mistakes: str) -> dict[str, str]:
    """{reference: where it is cited and what is wrong}."""
    use_rows, mistake_rows = rows(use), rows(mistakes)
    use_ids = [r[0] for r in use_rows]
    broken = {}
    for label, ids in (("ai/use_log.md", use_ids), ("ai/mistakes_log.md", [r[0] for r in mistake_rows])):
        for i in sorted({i for i in ids if ids.count(i) > 1}):
            broken[i] = f"{label} has more than one entry {i}"
    for r in mistake_rows:
        for cited in re.findall(ID, r[1]):
            if cited not in use_ids:
                broken.setdefault(cited, f"cited by {r[0]} in ai/mistakes_log.md; no such entry in ai/use_log.md")
    for r in use_rows:
        for sha in re.findall(HASH, r[-1]):
            if not is_commit(sha):
                broken.setdefault(sha, f"commit cited by {r[0]} in ai/use_log.md; not a commit of this repository")
    for name in sorted(set(re.findall(r"branch `([^`]+)`", use + mistakes))):
        if not branch_exists(name):
            broken[name] = "branch named in the logs; not in this repository or its remotes"
    return broken


def listed_open(text: str) -> set[str]:
    """The references ai/open_references.md lists: the first cell of each table row, in backticks."""
    return set(re.findall(r"^\| `([^`]+)` \|", text, re.M))


def commit_audit(use: str) -> list[dict]:
    cited: dict[str, list[str]] = {}
    for r in rows(use):
        for sha in re.findall(HASH, r[-1]):
            full = git("rev-parse", "--verify", "-q", f"{sha}^{{commit}}").stdout.strip()
            if full:
                cited.setdefault(full, []).append(r[0])
    log = git("log", "--all", "--no-merges", "--date=short", "--format=%H%x1f%ad%x1f%s%x1f%(trailers:key=AI-assisted,valueonly,separator=%x3B)%x1f%b%x1e").stdout
    audit = []
    for record in log.split("\x1e"):
        if not record.strip():
            continue
        sha, date, subject, trailer, body = record.strip("\n").split("\x1f")
        if not trailer and re.search(r"Co-authored-by:.*(Copilot|Claude)", body, re.I):
            trailer = "co-author line"
        audit.append(dict(commit=sha[:7], date=date, ai_trailer=trailer.strip(), cited_by=" ".join(cited.get(sha, [])),
                          subject=subject))
    return audit


def main(write: bool = True) -> int:
    use, mistakes = USE.read_text(), MISTAKES.read_text()
    broken = broken_references(use, mistakes)
    listed = listed_open(OPEN.read_text()) if OPEN.exists() else set()
    unlisted = {k: v for k, v in broken.items() if k not in listed}
    stale = sorted(listed - set(broken))
    audit = commit_audit(use)
    if write:
        with AUDIT.open("w", newline="") as f:
            w = csv.DictWriter(f, list(audit[0]))
            w.writeheader()
            w.writerows(audit)
    marked = sum(bool(a["ai_trailer"]) for a in audit)
    explained = sum(bool(a["cited_by"]) and not a["ai_trailer"] for a in audit)
    no_commit = [r[0] for r in rows(use) if not re.search(HASH, r[-1])]
    lines = [f"as of commit {git('rev-parse', '--short', 'HEAD').stdout.strip()}",
             f"use log: {len(rows(use))} entries; mistakes log: {len(rows(mistakes))} entries",
             f"broken references: {len(broken)}, of which listed in ai/open_references.md: {len(broken) - len(unlisted)}"]
    lines += [f"  {'open  ' if k in listed else 'BROKEN'} {k}: {v}" for k, v in sorted(broken.items())]
    lines += [f"  STALE  {k}: listed in ai/open_references.md but no longer broken" for k in stale]
    lines += [f"use-log entries that name no commit: {len(no_commit)} ({', '.join(no_commit)})",
              f"commits (all branches, merges left out): {len(audit)}; with an AI trailer: {marked}; "
              f"without one but cited by a use-log entry: {explained}; neither: {len(audit) - marked - explained}",
              f"result: {'FAIL' if unlisted or stale else 'PASS'}"]
    if write:
        OUT.write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    return 1 if unlisted or stale else 0


if __name__ == "__main__":
    sys.exit(main(write="--check" not in sys.argv[1:]))
