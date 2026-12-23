"""Run a SKY130A test. Check the simulator log even on a zero return code."""

import argparse
import bisect
import itertools
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import NamedTuple

SPICE = Path(__file__).resolve().parent
PDK = Path(os.environ.get("PDK_ROOT") or "~/.volare").expanduser().resolve()
TECH = PDK / "sky130A/libs.tech"
INIT = "set num_threads=1\nset skywaterpdk\n"
BENCHES = ("single_osc", "pair_lock", "xor_9osc")


Row = tuple[float, ...]
Rows = Sequence[Row]


def window(rows: Rows, start: float, end: float) -> list[Row]:
    if (
        not rows
        or not rows[0]
        or any(
            len(row) != len(rows[0]) or not all(map(math.isfinite, row)) for row in rows
        )
    ):
        raise ValueError("malformed transient")
    times = [row[0] for row in rows]
    if any(a >= b for a, b in itertools.pairwise(times)):
        raise ValueError("times must be strictly increasing")
    if not times[0] <= start < end <= times[-1]:
        raise ValueError("incomplete transient")

    def interpolate(t: float) -> Row:
        j = bisect.bisect_left(times, t)
        if times[j] == t:
            return rows[j]
        a, b = rows[j - 1 : j + 1]
        k = (t - a[0]) / (b[0] - a[0])
        return (t, *(x + k * (y - x) for x, y in zip(a[1:], b[1:], strict=True)))

    return [
        interpolate(start),
        *rows[bisect.bisect_right(times, start) : bisect.bisect_left(times, end)],
        interpolate(end),
    ]


def average(rows: Rows, fn: Callable[[Row], float]) -> float:
    values = [fn(row) for row in rows]
    return sum(
        (a + b) * (y[0] - x[0]) / 2
        for x, y, a, b in zip(rows[:-1], rows[1:], values[:-1], values[1:], strict=True)
    ) / (rows[-1][0] - rows[0][0])


def rising_edges(rows: Rows, col: int, threshold: float = 0.0) -> list[float]:
    return [
        a[0] + (threshold - a[col]) * (b[0] - a[0]) / (b[col] - a[col])
        for a, b in itertools.pairwise(rows)
        if a[col] < threshold <= b[col]
    ]


class XorCase(NamedTuple):
    inputs: str
    similarity: float
    power: float | None
    passed: bool


def xor_trace(path: Path) -> tuple[list[Row], list[XorCase]]:
    """Measure four separate circuits over 420 to 680 ns. Older recordings omit currents."""
    rows: list[Row] = []
    with path.open() as f:
        for line in f:
            raw = tuple(map(float, line.split()))
            if len(raw) not in (16, 24) or any(t != raw[0] for t in raw[::2]):
                raise ValueError(f"Bad time or column count in {path}")
            rows.append((raw[0], *raw[1::2]))
    sample = window(rows, 420e-9, 680e-9)

    def score(k: int, label: str) -> XorCase:
        a, b = 1 + 2 * k, 2 + 2 * k
        power = None
        if len(sample[0]) == 13:
            power = -1.8e6 * average(sample, lambda r: r[9 + k])
        # Time-weighted means keep adaptive sampling from biasing the score.
        ma = average(sample, lambda r: r[a])
        mb = average(sample, lambda r: r[b])
        aa = average(sample, lambda r: (r[a] - ma) ** 2)
        bb = average(sample, lambda r: (r[b] - mb) ** 2)
        ab = average(sample, lambda r: (r[a] - ma) * (r[b] - mb))
        rho = ab / math.sqrt(aa * bb) if aa * bb > 0 else 0.0
        running = all(len(rising_edges(sample, c)) >= 2 for c in (a, b))
        signed = rho if label[0] == label[1] else -rho
        passed = running and min(aa, bb) >= 0.10 and signed >= 0.85
        return XorCase(label, rho, power, passed)

    return sample, [score(k, f"{k:02b}") for k in range(4)]


def report(folder: Path) -> str:
    text = (folder / "ngspice.log").read_text(errors="replace")
    if re.search(r"(?im)^\s*(?:fatal|error)[: ]|simulation\(s\) aborted", text):
        raise RuntimeError(f"Simulator error in {folder}/ngspice.log")
    if not re.search(r"(?m)^ngspice-\S+ done\s*\Z", text):
        raise RuntimeError(f"Simulation did not finish in {folder}")
    return text


def execute(folder: Path) -> str:
    with (folder / "ngspice.log").open("w") as log:
        result = subprocess.run(
            ["ngspice", "-b", "bench.spice"],
            cwd=folder,
            stdout=log,
            stderr=subprocess.STDOUT,
            env={**os.environ, "LC_ALL": "C"},
        )
        if result.returncode:
            log.write(f"\nError: ngspice exited with {result.returncode}\n")
    return report(folder)


def waveform(folder: Path, log: str) -> list[Row]:
    with (folder / "wave.txt").open() as wave:
        rows = [tuple(map(float, line.split())) for line in wave]
    counts = re.findall(r"No\. of Data Rows\s*:\s*(\d+)", log)
    if not rows or not counts or len(rows) != int(counts[-1]):
        raise ValueError(f"Incomplete recording in {folder}/wave.txt")
    return rows


def simulate(folder: Path, deck: str, *includes: str) -> list[Row]:
    """Reuse a completed transient only when every input file is identical."""
    folder.mkdir(exist_ok=True)
    files = {"bench.spice": deck.encode(), ".spiceinit": INIT.encode()}
    files.update({name: (SPICE / name).read_bytes() for name in includes})
    if any(folder.iterdir()):
        for name, data in files.items():
            item = folder / name
            if not item.is_file() or item.read_bytes() != data:
                raise ValueError(
                    f"{name} changed, use a new directory instead of {folder}"
                )
    else:
        for name, data in files.items():
            (folder / name).write_bytes(data)
    log = report(folder) if (folder / "wave.txt").is_file() else execute(folder)
    return waveform(folder, log)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pdk-root", type=Path, default=PDK)
    parser.add_argument(
        "--corner", choices=("tt", "ff", "ss", "sf", "fs"), default="tt"
    )
    parser.add_argument("--temp", type=float, default=27)
    parser.add_argument("--bench", choices=BENCHES, nargs="+", default=BENCHES)
    parser.add_argument(
        "--xor-shil-offset",
        type=float,
        default=0,
        help="volts subtracted from array gate bias at full XOR SHIL drive",
    )
    parser.add_argument(
        "--mc", type=int, default=0, help="number of mismatch trials per bench"
    )
    parser.add_argument("--seed", type=int, default=1, help="first mismatch seed")
    parser.add_argument(
        "--out", type=Path, required=True, help="parent directory for run logs"
    )
    args = parser.parse_args()
    library = (
        args.pdk_root.expanduser().resolve()
        / "sky130A/libs.tech/ngspice/sky130.lib.spice"
    )
    if not library.is_file():
        parser.error(f"missing SKY130A model library at {library}")
    library = library.resolve()
    if args.mc < 0 or args.seed < 1:
        parser.error("mc must be nonnegative and seed must be positive")
    section = args.corner + ("_mm" if args.mc else "")
    args.out.mkdir(exist_ok=True, parents=True)
    passed = True
    for seed in range(args.seed, args.seed + max(1, args.mc)):
        for bench in args.bench:
            prefix = f"{bench}-{section}-{args.temp:g}C-{seed}-"
            run = Path(tempfile.mkdtemp(prefix=prefix, dir=args.out)).resolve()
            deck = (SPICE / f"tb_{bench}.spice").read_text()
            if bench == "xor_9osc":
                deck = deck.replace(
                    ".param shil_offset=0", f".param shil_offset={args.xor_shil_offset}"
                )
            # The 0.8 um cross-coupled PFET needs at least 0.42 um at L=0.5 um.
            model_setup = (
                f'.lib "{library}" {section}\n'
                f".option scale=1u seed={seed} seedinfo\n"
                f".param buf_input_scale=0.55\n.temp {args.temp}"
            )
            deck = deck.replace('.include "models_bsim3.spice"', model_setup)
            shutil.copyfile(SPICE / "cells.spice", run / "cells.spice")
            deck = deck.replace("/tmp/spice_xor_waves.txt", "waveforms.txt")
            (run / "bench.spice").write_text(deck)
            (run / ".spiceinit").write_text(INIT)
            log = run / "ngspice.log"
            try:
                text = execute(run)
                success = bool(re.search(r"(?m)^OVERALL RESULT: .*PASS", text))
                if bench == "xor_9osc":
                    _, scores = xor_trace(run / "waveforms.txt")
                    success = success and all(row.passed for row in scores)
            except (OSError, RuntimeError, ValueError) as exc:
                print(exc, file=sys.stderr)
                success = False
            print(f"{'PASS' if success else 'FAIL'} {log}", flush=True)
            if not success:
                passed = False
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
