"""Let a SKY130 ring run for eight ticks with its reference input held low."""

import argparse
import json
import random
from bisect import bisect_right
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, replace
from itertools import pairwise, product
from pathlib import Path
from typing import Literal

from clock_layout import prepare
from run_sky130 import TECH, Row, Rows, average, rising_edges, simulate, window
from timing import DRIFTS, pulse_train
from tracker_power import connect, extract
from tracking import NS, PERIOD, grid, predict, stream

GAP = 8
END = 20 + GAP * PERIOD
Mode = Literal["learn", "fixed", "clamp"]
WARMUP = 330


@dataclass(frozen=True)
class Case:
    seed: int | None = None
    drift: float = 0.
    mode: Mode = "learn"
    model: str = "tt"
    supply: float = 1.8
    temp: int = 27
    mismatch: int = 0
    fine: bool = False
    observations: int = 64
    charge_fc: float | None = None


def clocks(case: Case) -> tuple[list[float], list[float]]:
    """All times in ns. Only the first list goes to the circuit."""
    clean, observed = stream(case.seed, case.drift)
    ticks = [WARMUP + n*PERIOD + t*NS for n, t in enumerate(observed[:case.observations])]
    first = WARMUP + len(ticks)*PERIOD + clean[len(ticks)]*NS
    return ticks, [first + n*PERIOD*(1 + case.drift) for n in range(GAP)]


def slots(case: Case, gain: float, bits: int = 16) -> list[float]:
    """Unwrapped 32-slot predictions. No time converter is modeled."""
    observed = grid(stream(case.seed, case.drift)[1][:case.observations], 32)
    phases = predict("rate", gain, observed, extra=GAP-1, bits=bits)
    return [WARMUP + n*PERIOD + t*NS
            for n, t in enumerate(grid(phases[-GAP:], 32), len(observed))]


def output_gate(nor: str, both: str, latch: str) -> str:
    """Remember the first input. Release the output only while the ring is low."""
    return "\n".join([
        nor, both, latch,
        connect("Xseen", nor, {"A": "rst", "B": "waiting", "Y": "seen"}),
        connect("Xwait", nor, {"A": "tick", "B": "seen", "Y": "waiting"}),
        connect("Xhold", latch, {"D": "dd", "GATE_N": "ringout", "RESET_B": "seen", "Q": "enable"}),
        connect("Xbuffer", both, {"A": "enable", "B": "ringout", "X": "q"}),
    ])


def bench(case: Case, ticks: list[float], library: Path, extracted: str, gate: str = "") -> str:
    u = case.supply
    release = WARMUP + 5
    model = case.model + ("_mm" if case.mismatch else "")
    # The gated mismatch model can overflow during the first DC solve.
    # Start directly with conductance stepping. Keep the power ramp.
    dc = " noopiter" if gate and case.mismatch else ""
    step = .0625 if case.fine else .125
    drive = f"Venable rst 0 PWL(0 0 5n {u} {release}n {u} {release+.25}n 0)"
    enable, plate, pins = "rst", "hold", "rst dd 0 vb hold"
    match case.mode:
        case "fixed":
            # Bias selected on a clean 40 ns training clock. Ideal generators are free.
            drive = "Venable vk 0 PWL(0 0 5n .67)\nVref vb 0 PWL(0 0 5n .6969)"
            enable, plate, pins = "vk", "vb", "vk dd 0 vb"
        case "clamp":
            drive += "\nVref hold 0 PWL(0 0 5n .69973)"
        case "learn":
            if case.charge_fc is not None:
                # Diagnostic only. Apply a signed charge after the input is low.
                t = ticks[-1] + 25
                current = case.charge_fc / 2
                drive += f"\nItest 0 hold PWL(0 0 {t}n 0 {t+.1}n {current}u {t+2}n {current}u {t+2.1}n 0)"
    ref = " i(Vref)" if case.mode in ("clamp", "fixed") else ""
    output = "q"
    if gate:
        if case.mode != "learn":
            raise ValueError("the gate needs the learning circuit's reset")
        output = "ringout"
        gate += "\n"
        ref += " v(ringout) v(seen) v(waiting) v(enable)"
    return f"""SKY130 clock holdover
.lib "{library}" {model}
.option scale=1u seed={case.mismatch or 1} seedinfo reltol=1e-4 vntol=1e-6 abstol=1e-13{dc}
.temp {case.temp}
{extracted}
Vdd dd 0 PWL(0 0 5n {u})
Vin tick 0 {pulse_train(ticks, u)}
{drive}
Xdut tick {output} {pins} physical
{gate}Cload q 0 5f
.tran {step}n {ticks[-1]+END:.8f}n
.control
run
set wr_singlescale
set numdgt=12
wrdata wave.txt v(tick) v(q) v({plate}) v(vb) v(dd) i(Vdd) i(Vin) v({enable}) i(Venable){ref}
quit
.endc
.end
"""


@dataclass(frozen=True)
class Measurement:
    edges: list[float]
    active: float
    silent: float
    startup_pj: float
    hold_mv: float
    before_mv: float
    low: float
    high: float
    bad_windows: list[int]

    def energy_pj(self, ticks: Sequence[float]) -> float:
        driven = ticks[-1] + 20.25 - ticks[0]
        return self.startup_pj + (self.active * driven + self.silent * GAP * PERIOD) / 1000


def pulse_quality(
    rows: Rows, ticks: Sequence[float], supply: float, column: int,
) -> tuple[list[float], float, float, list[int]]:
    """Score either pulse output without consulting the ideal clock."""
    # Last 16 driven windows, then eight consecutive 40 ns windows. Never discard glitches.
    cuts = [(x+y)/2 for x, y in pairwise(ticks[-17:])] + [ticks[-1]+20+i*PERIOD for i in range(GAP+1)]
    q = [t*1e9 for t in rising_edges(rows, column, supply/2)]
    times = [r[0]*1e9 for r in rows]
    low, high, bad = 0., 1., []
    for i, (a, b) in enumerate(pairwise(cuts), GAP+1-len(cuts)):
        values = [r[column]/supply for r in rows[bisect_right(times, a):bisect_right(times, b)]]
        lo, hi = min(values), max(values)
        low, high = max(low, lo), min(high, hi)
        if sum(a < t <= b for t in q) != 1 or lo > .2 or hi < .8:
            bad.append(i)
    return [t for t in q if t > ticks[-1]+20], low, high, bad


def readback(rows: Rows, ticks: list[float], supply: float) -> Measurement:
    """Report every rising edge in order. No target or expected rate enters this function."""
    if not rows or not ticks or len(rows[0]) not in (10, 11):
        raise ValueError("missing measurements")
    begin = ticks[0] - .25
    if abs(rows[-1][0]*1e9 - ticks[-1] - END) > .001:
        raise ValueError("incomplete transient")
    gap = (ticks[-1]+20)*1e-9
    active = window(rows, begin*1e-9, gap)
    silent = window(rows, gap, rows[-1][0])
    startup = window(rows, 0, begin*1e-9)
    for t, actual in zip(ticks, rising_edges(rows, 1, supply/2), strict=True):
        if abs(actual*1e9 - t) > .001:
            raise ValueError("input edge displaced by more than 1 ps")
    if any(abs(r[1]) > 1e-5 for r in silent if r[0] > gap + .251e-9):
        raise ValueError("input moved during the gap")
    if any(abs(r[5]-supply) > 1e-5 for r in rows if r[0] > 5e-9):
        raise ValueError("supply moved after startup")

    q, low, high, bad = pulse_quality(rows, ticks, supply, 2)

    def total(r: Row) -> float:
        # Net power delivered by the rail, input, reset or bias pins, in microwatts.
        return -1e6 * (r[5]*r[6] + r[1]*r[7] + r[8]*r[9] + (r[3]*r[10] if len(r) == 11 else 0.))

    return Measurement(q, average(active, total), average(silent, total),
                       average(startup, total)*begin/1000, average(silent, lambda r: r[3]*1000),
                       active[-1][3]*1000, low, high, bad)


def cases() -> dict[str, list[Case]]:
    nominal = [Case(drift=d) for d in DRIFTS]
    both: tuple[Mode, ...] = ("learn", "fixed")
    controls: tuple[Mode, ...] = ("fixed", "clamp")
    corners = [Case(None, d, "learn", m, v, t) for m, t, v, d in product(
        ("tt", "ss", "ff", "sf", "fs"), (-40, 27, 85), (1.71, 1.8, 1.89), (-.02, .02))]
    noisy = [Case(seed, d, mode) for seed, d, mode in product(range(1000, 1016), DRIFTS, both)]
    repeat = [*nominal, *noisy[:6], Case(None, -.02, "learn", "ss", 1.71, -40),
              Case(None, .02, "learn", "sf", 1.89, 85)]
    # Unseen speeds. Interrupt each clock after 8 and again after 31 changed intervals.
    rng = random.Random(18367)
    fresh = [Case(seed, rng.uniform(-.02, .02)) for seed in range(5000, 5050)]
    return {
        "clean": nominal + [replace(c, mode=m) for m in controls for c in nominal],
        "charge": [replace(c, charge_fc=q) for c in nominal for q in (-5.8, 0., 5.8)],
        "noisy": noisy,
        "corners": [c for c in corners if c not in nominal],
        "passives": [Case(None, d, "learn", m) for m, d in product(("ll", "lh", "hl", "hh"), (-.02, .02))],
        "mismatch": [Case(drift=d, mismatch=k) for k, d in product(range(100, 132), (-.02, .02))],
        "fine": [replace(c, fine=True) for c in repeat],
        "fresh": [replace(c, observations=n) for c in fresh for n in (41, 64)],
    }


def main() -> None:
    groups = cases()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--suite", choices=groups, nargs="+", default=list(groups))
    parser.add_argument("--gate", type=Path, metavar="HD", help="add an output gate from this cell library to learning rings")
    args = parser.parse_args()
    out: Path = args.out
    layout = out / "layout"
    prepare(layout)
    library = (TECH / "ngspice/sky130.lib.spice").resolve(strict=True)

    gate = ""
    if args.gate:
        names = [f"sky130_fd_sc_hd__{name}_1" for name in ("nor2", "and2", "dlrtn")]
        cells = extract(out / "io", args.gate.resolve(), names)
        gate = output_gate(*(cells[name] for name in names))

    def run(item: tuple[Path, Case]) -> str:
        folder, c = item
        cell = "fixed_cell" if c.mode == "fixed" else "speed_cell"
        extracted = (layout / cell / "pex.spice").read_text()
        ticks, truth = clocks(c)
        deck = bench(c, ticks, library, extracted, gate)
        rows = simulate(folder, deck)
        startup = ""
        if gate:
            peak = max(r[2] for r in rows if r[0]*1e9 < ticks[0]-.25)
            startup = f" peak before input {peak/c.supply:.3f} of supply"
            rows = [r[:10] for r in rows]
        data = readback(rows, ticks, c.supply)
        result = {"case": asdict(c), "truth": truth, **asdict(data)}
        (folder / "result.json").write_text(json.dumps(result, indent=2) + "\n")
        err = [round(x-t, 4) for x, t in zip(data.edges, truth, strict=False)]
        return (f"{folder.name} {c.mode} {len(data.edges)} edges {err[::7]} ns bad={data.bad_windows}"
                f" {data.energy_pj(ticks):.3f} pJ{startup}")

    jobs = [(out / f"{name}-{i:03}", c) for name in args.suite for i, c in enumerate(groups[name])
            if not gate or c.mode == "learn"]
    with ThreadPoolExecutor(max_workers=4) as pool:
        for i, status in enumerate(pool.map(run, jobs), 1):
            print(f"{i}/{len(jobs)} {status}", flush=True)


if __name__ == "__main__":
    main()
