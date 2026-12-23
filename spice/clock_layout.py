"""Build both clock cells, then reopen the GDS files for physical checks and simulation."""

import os
import re
import shutil
import subprocess
import tempfile
from collections import Counter
from pathlib import Path
from xml.etree.ElementTree import parse

from run_sky130 import PDK as PDK
from run_sky130 import SPICE
from run_sky130 import TECH as TECH

LAYOUT = SPICE.parent / "layout"
MAGIC = ("magic", "-dnull", "-noconsole", "-rcfile", str(TECH / "magic/sky130A.magicrc"))


def run(folder: Path, log: str, *cmd: str, cell: str = "") -> str:
    result = subprocess.run(
        cmd,
        cwd=folder,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        env={**os.environ, "PDK_ROOT": str(PDK), "CLOCK_CELL": cell, "LC_ALL": "C"},
    )
    (folder / log).write_text(result.stdout)
    result.check_returncode()
    return result.stdout


def check_extraction(folder: Path, log: str) -> None:
    if "Total DRC errors found: 0" not in log.splitlines() or "electrically shorted" in log:
        raise RuntimeError(f"layout check failed in {folder}")
    # The original ring has 32 dummy fingers with both ends on the same island.
    # Match every warning to its actual net, including repeats.
    warnings = (folder / "errors.txt").read_text()
    names = re.findall('device missing 1 terminal;\\s+connecting remainder to node ([^"]+)"', warnings)
    parts = (
        line.split() for line in (folder / "pex.spice").read_text().splitlines() if line.startswith("X")
    )
    tied = Counter(p[1] for p in parts if p[1] == p[3] and p[2] == p[4] and p[2] in ("vdd", "vss"))
    if (
        len(names) != 32
        or warnings.count("feedback add") != len(names)
        or Counter(n.replace("/", ".") for n in names) != tied
    ):
        raise RuntimeError(f"unexpected extraction warning in {folder}")


def compare(folder: Path, cell: str) -> None:
    run(
        folder,
        "netgen.log",
        "netgen",
        "-batch",
        "lvs",
        "lvs.spice physical",
        f"../reference.spice {cell}",
        str(TECH / "netgen/sky130A_setup.tcl"),
        "match.out",
    )
    # Netgen also exits zero after a mismatch.
    report = (folder / "match.out").read_text()
    if (
        "Final result: Circuits match uniquely." not in report.splitlines()
        or "MISMATCH" in report
        or "property error" in report.lower()
    ):
        raise RuntimeError(f"netlist mismatch in {folder}")


def inspect_gds(out: Path, cell: str) -> Path:
    """Reopen the written chip geometry in both checkers before using any voltages."""
    folder = out / cell
    folder.mkdir()
    drawing = f"{cell}.gds"
    (out / drawing).rename(folder / drawing)
    run(
        folder,
        "klayout.log",
        "klayout",
        "-b",
        "-rd",
        f"input={drawing}",
        "-rd",
        "report=report.xml",
        "-rd",
        "feol=true",
        "-rd",
        "beol=true",
        "-rd",
        "offgrid=true",
        "-rd",
        "floating_met=true",
        "-rd",
        "seal=false",
        "-r",
        str(TECH / "klayout/drc/sky130A_mr.drc"),
    )
    report = parse(folder / "report.xml")
    markers = report.find("items")
    names = {e.text for e in report.findall("categories/category/name")}
    if not {"urpm.1a", "capm.2b_a", "nwell_angle"}.issubset(names):
        raise RuntimeError(f"Incomplete KLayout checks in {folder}")
    if markers is None or len(markers) or report.findtext("top-cell") != cell:
        raise RuntimeError(f"Check {folder}/report.xml for missing checks or layout errors")
    log = run(folder, "magic.log", *MAGIC, str(LAYOUT / "clock/read.tcl"), cell=cell)
    if "Total DRC errors found: 0" not in log.splitlines() or "electrically shorted" in log:
        raise RuntimeError(f"Magic layout check failed in {folder}")
    compare(folder, cell)
    return folder


def build(out: Path) -> None:
    out.mkdir(parents=True)
    shutil.copy(LAYOUT / "diff_ring_osc4_core.gds", out)
    run(out, "build.log", *MAGIC, str(LAYOUT / "clock/build.tcl"))
    sources = (LAYOUT / "ref_lvs.spice", SPICE / "phase_io.spice", SPICE / "speed_memory.spice")
    (out / "reference.spice").write_text("\n".join(p.read_text() for p in sources))
    for cell in ("speed_cell", "fixed_cell"):
        folder = inspect_gds(out, cell)
        check_extraction(folder, (folder / "magic.log").read_text())
        print(f"{cell} passed Magic, KLayout and LVS, 32 tied dummies accounted for", flush=True)


def prepare(out: Path) -> None:
    """Never reuse old simulation decks after a change to the circuit or its layout."""
    if not out.exists():
        build(out)
        return
    with tempfile.TemporaryDirectory() as folder:
        fresh = Path(folder) / "layout"
        build(fresh)
        for name in ("reference.spice", "speed_cell/pex.spice", "fixed_cell/pex.spice"):
            if (fresh / name).read_bytes() != (out / name).read_bytes():
                raise ValueError(f"{name} changed, use a new output directory")
