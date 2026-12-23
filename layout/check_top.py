"""Read the saved 4x4 candidate back from GDS. Failure is expected for this revision."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

TOP = "kuramoto_chip4x4_top"
SOURCE = Path(__file__).resolve().with_name("failed-top")
PDK = Path(os.environ.get("PDK_ROOT") or "~/.volare").expanduser().resolve() / "sky130A/libs.tech"


def main() -> int:
    folder = Path(tempfile.mkdtemp(prefix="tile-lvs-"))
    print(f"Logs in {folder}", flush=True)
    for name in (f"{TOP}.gds", f"ref_{TOP}_lvs.spice", "readback.tcl"):
        shutil.copyfile(SOURCE / name, folder / name)

    def run(log: str, *cmd: str) -> str:
        output = subprocess.run(cmd, cwd=folder, text=True, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, env={**os.environ, "PDK_ROOT": str(PDK.parents[1])})
        (folder / log).write_text(output.stdout)
        output.check_returncode()
        return output.stdout

    magic = run("magic.log", "magic", "-dnull", "-noconsole", "-rcfile",
                str(PDK / "magic/sky130A.magicrc"), "readback.tcl")
    if not all((folder / f"{mode}.spice").is_file() for mode in ("hier", "flat")):
        raise RuntimeError(f"extraction failed, check {folder / 'magic.log'}")
    ok = "Total DRC errors found: 0" in magic.splitlines() and "electrically shorted" not in magic
    for line in magic.splitlines():
        if "Total DRC" in line or "electrically shorted" in line:
            print(line)
    for name, cell in (("hier", TOP), ("flat", "auditflat")):
        # Netgen can exit 0 on mismatches. Inspect the final result, not subcell matches.
        report = run(f"{name}.log", "netgen", "-batch", "lvs", f"{name}.spice {cell}",
                     f"ref_{TOP}_lvs.spice {TOP}", str(PDK / "netgen/sky130A_setup.tcl"), f"{name}.out")
        verdict = report.partition("Final result:")[2].strip()
        ok &= verdict.startswith("Circuits match uniquely.") and "MISMATCH" not in report
        print(name, verdict.splitlines()[0] if verdict else "missing result")
        for line in report.splitlines():
            if "MISMATCH" in line:
                print(line)
    return int(not ok)


if __name__ == "__main__":
    sys.exit(main())
