"""The version of every tool the flow runs, written to results/tool_versions.txt.

    python -m src.common.versions

Most tools run in containers, so their versions are fixed by the image. Three run on the host: Python with
its packages, Icarus Verilog (the model check and the gate-level simulations), and Yosys for Tutorial 4's
SPM flow only (src/cell/spm_design.py), which needs -dont_use and so a Yosys newer than the 0.33 that the
option 2 handout fixes for mapping. Their versions depend on the machine, which is why they are recorded.
"""

from __future__ import annotations

import os
import platform
import re
import subprocess
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "results/tool_versions.txt"
IMAGES = {"layout": os.getenv("LAYOUT_IMAGE", "dd2-layout-tools"), "yosys": os.getenv("YOSYS_IMAGE", "dd2-yosys"),
          "sta": os.getenv("STA_IMAGE", "dd2-opensta")}
PACKAGES = ("gdsfactory", "klayout", "numpy", "pytest")


def first_line(cmd: list[str], pattern: str = r"\S.*") -> str:
    """The first output line of a command that matches, or what went wrong."""
    try:
        p = subprocess.run(cmd, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120)
    except (OSError, subprocess.TimeoutExpired) as error:
        return f"not available ({type(error).__name__})"
    if "Unable to find image" in p.stdout:
        return "image not built (make setup)"
    found = re.search(pattern, p.stdout, re.M)
    return found[0].strip() if found else f"no version in the output (exit {p.returncode})"


def container(image: str, *cmd: str) -> list[str]:
    return ["docker", "run", "--rm", "--entrypoint", cmd[0], image, *cmd[1:]]


def versions() -> list[tuple[str, str, str]]:
    """(tool, where it runs, version)."""
    layout, yosys, sta = IMAGES["layout"], IMAGES["yosys"], IMAGES["sta"]
    rows = [
        ("Yosys (mapping, AIGs, equivalence)", yosys, first_line(container(yosys, "yosys", "-V"))),
        ("ABC", yosys, first_line(container(yosys, "yosys-abc", "-c", "version"), r"UC Berkeley, ABC.*")),
        ("Magic", layout, first_line(container(layout, "magic", "--version"))),
        ("Netgen", layout, first_line(container(layout, "netgen", "-batch", "quit"), r"Netgen \S+")),
        ("ngspice", layout, first_line(container(layout, "ngspice", "--version"), r"ngspice-\S+.*")),
        ("OpenSTA", sta, first_line(container(sta, "sta", "-version"))),
        ("Icarus Verilog", "host", first_line(["iverilog", "-V"])),
        ("Yosys (Tutorial 4's SPM flow only)", "host", first_line(["yosys", "-V"])),
        ("Python", "host", platform.python_version()),
    ]
    for package in PACKAGES:
        try:
            rows.append((package, "host, Python", version(package)))
        except PackageNotFoundError:
            rows.append((package, "host, Python", "not installed"))
    return rows


def main() -> None:
    rows = versions()
    width = max(len(tool) for tool, _, _ in rows)
    where = max(len(place) for _, place, _ in rows)
    text = "\n".join(f"{tool:<{width}}  {place:<{where}}  {found}" for tool, place, found in rows) + "\n"
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(text)
    print(text, end="")


if __name__ == "__main__":
    main()
