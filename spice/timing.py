"""Withhold tick 64 from a SKY130 follower. Score its first edge after pulse 63 ends."""

import argparse
import json
import sys
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass
from pathlib import Path

from run_sky130 import SPICE as SPICE
from run_sky130 import TECH, Rows, average, rising_edges, window
from run_sky130 import simulate as simulate

sys.path.insert(0, str(SPICE.parent / "sim"))
from tracking import NS, PERIOD, Method, grid, predict, rmse, stream

# Selected on a clean 40 ns input. Controls retain the same bias and initial state.
DRIFTS = (-.02, 0., .02)


@dataclass(frozen=True)
class Result:
    seed: int | None
    drift: float
    mode: str
    target: float
    circuit: float
    edges: int
    uW: float
    lag: float
    slots: float
    rate: float
    last: float


def pulse_train(ticks: Sequence[float], supply: float = 1.8) -> str:
    """20 ns high, 0.5 ns transitions. The final falling edge leaves the pin low."""
    pulses = ["0 0"]
    pulses.extend(f"{t-.25:.8f}n 0 {t+.25:.8f}n {supply} {t+19.75:.8f}n {supply} {t+20.25:.8f}n 0"
                  for t in ticks)
    return "PWL(" + " ".join(pulses) + ")"


def bench(ticks: list[float], library: Path, coupling: float, step: float) -> str:
    return f"""One-way clock follower
.lib "{library}" tt
.option scale=1u seed=1
.param buf_input_scale=.55
.temp 27
.include "cells.spice"
Vdd vdd 0 1.8
Vbias vb 0 0.73
Venable vk 0 {coupling}
Vinput ap 0 {pulse_train(ticks)}
Bcomp an 0 V=1.8-v(ap)
Xb bp bn bqp bqn vb 0 0 vdd 0 0 vdd 0 diff_ring_osc4
Xab ap an bp bn vk vdd 0 coupler_plus_1way
.ic v(bp)=1.38 v(bn)=0.6
.tran {step}n {ticks[-1]+60:.8f}n uic
.control
run
set wr_singlescale
set numdgt=15
wrdata wave.txt v(ap,an) v(bp,bn) i(Vdd)
quit
.endc
.end
"""


def measure(rows: Rows, ticks: list[float]) -> tuple[float, int, float]:
    """Check the actual drive edges. The decision window never uses the hidden tick."""
    if not rows or not ticks or len(rows[0]) != 4 or abs(rows[-1][0]*1e9 - ticks[-1] - 60) > .001:
        raise ValueError("incomplete transient")
    active = window(rows, ticks[0]*1e-9, rows[-1][0])
    for t, observed in zip(ticks, rising_edges(rows, 1), strict=True):
        if abs(observed * 1e9 - t) > .001:
            raise ValueError("input edge displaced by more than 1 ps")
    edges = [t * 1e9 for t in rising_edges(rows, 2) if ticks[-1]+20 < t*1e9 <= ticks[-1]+60]
    if not edges:
        raise ValueError("missing output edge")
    return edges[0], len(edges), average(active, lambda r: -1.8e6 * r[3])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True, help="new directory for decks, waveforms and results")
    out = parser.parse_args().out
    library = (TECH / "ngspice/sky130.lib.spice").resolve(strict=True)
    out.mkdir(parents=True)
    cases = []
    for seed in (None, *range(1000, 1016)):
        for d in DRIFTS:
            cases.append((seed, d, "on"))
            if seed is None:
                cases.append((seed, d, "off"))
            if seed in (None, 1000):
                cases.append((seed, d, "fine"))

    def run(case: tuple[int | None, float, str]) -> Result:
        seed, drift, mode = case
        clean, obs = stream(seed, drift)
        ticks = [n*PERIOD + t*NS for n, t in enumerate(obs)]
        target = len(obs)*PERIOD + clean[-1]*NS
        folder = out / f"{seed}-{drift}-{mode}"
        deck = bench(ticks, library, 0. if mode == "off" else .72, .0625 if mode == "fine" else .25)
        rows = simulate(folder, deck, "cells.spice")
        edge, count, power = measure(rows, ticks)

        def slot_error(method: Method) -> float:
            # Assign the phase slot to the same 40 ns window as the physical ring.
            coarse = grid(predict(method, .5, grid(obs, 32)), 32)[-1]
            end = ticks[-1] + 60
            return round(end - (end - coarse*NS) % PERIOD - target, 6)

        return Result(seed, drift, mode, round(target, 6), round(edge-target, 6), count, round(power, 4),
                      slot_error("lag"), slot_error("rate"),
                      round((predict("rate", .5, obs)[-1] - clean[-1])*NS, 6), round((obs[-1]-clean[-1])*NS, 6))

    records = []
    with ThreadPoolExecutor(max_workers=4) as pool:
        for r in pool.map(run, cases):
            records.append(r)
            print(f"{len(records)}/{len(cases)}  {r.seed} {r.drift:+.0%} {r.mode} {r.circuit:+.4f} ns", flush=True)
    data = ",\n".join(json.dumps(asdict(r)) for r in records)
    (out / "timing_runs.js").write_text(f"const timing = [\n{data}\n];\n")
    for d in DRIFTS:
        noisy = [r for r in records if r.drift == d and r.mode == "on" and r.seed is not None]
        print(f"{d:+.0%} RMS ns", {k: round(rmse([getattr(r, k) for r in noisy]), 4)
                                for k in ("circuit", "lag", "slots", "rate", "last")})


if __name__ == "__main__":
    main()
