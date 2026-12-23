"""Does a loop of three repelling rings preserve the direction of a brief start sequence?"""

import argparse
import csv
import sys
from concurrent.futures import ProcessPoolExecutor
from itertools import permutations
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Literal, NamedTuple

import numpy as np
from pvt import Corner, Wave, energy, level, power, rising, source
from run_sky130 import simulate

LINKS = ("ab", "bc", "ca")
SLOT = 1200
# Times in ns relative to the first release. The last case moves only C relative to (0,6,3).
STARTS = (*((a, b, c) for a, b, c in permutations((0, 3, 6))), (0, 6, 9))
C_ONLY = (STARTS[1], STARTS[-1])
Topology = Literal["triangle", "path", "off", "direct"]
CIRCUITS: tuple[Topology, ...] = ("triangle", "path", "off", "direct")


class Trial(NamedTuple):
    topology: Topology
    env: Corner = Corner()
    step: float = 0.35
    starts: tuple[tuple[int, int, int], ...] = STARTS

    def includes(self) -> tuple[str, ...]:
        if self.topology == "direct":
            return ("phase_io.spice", "turns.spice")
        return ("phase_io.spice", "cells.spice", "rev1_edge.spice")


def deck(test: Trial) -> str:
    dd = test.env.vdd
    stop = SLOT * len(test.starts)
    direct = test.topology == "direct"
    inputs, cells, probes = [], [], []
    if not direct:
        # Write 10 to all three edges, once. Only reset and apply change thereafter.
        inputs = [
            "Vbias bias 0 .72",
            "Vk k 0 .74",
            source("serial", [(0, dd), (33, dd), (33.5, 0)]),
            source(
                "clk",
                [(0, 0)]
                + [(k + d, v) for k in (12, 45) for d, v in ((0, 0), (0.5, dd), (8, dd), (8.5, 0))],
            ),
        ]

    def taps(n: str) -> str:
        return f"{n}p {n}n {n}qp {n}qn"

    for side, link in enumerate(LINKS):
        a, b = link[0], link[1]
        resets = [(0.0, dd)]
        enable = [(0.0, 0.0)]
        drive = dd if test.topology == "triangle" or (test.topology == "path" and a != "c") else 0
        for i, times in enumerate(test.starts):
            start, end = i * SLOT, (i + 1) * SLOT
            # In the independent C-only runs keep both possible ramps on the time grid.
            # Only the voltage at the two intermediate points may change.
            choices = C_ONLY if len(test.starts) == 1 and times in C_ONLY else (times,)
            points = sorted({cue[side] + j for cue in choices for j in (0, 1)})
            resets.extend((start + 60 + k, dd if k <= times[side] else 0.0) for k in points)
            resets.extend([(end, 0), (end + 1, dd)])
            enable.extend([(start + 90, 0), (start + 91, drive), (end, drive), (end + 1, 0)])
        inputs.append(source("r" + a, resets))
        cells.append(f"Xi{a} r{a} n{a} dd 0 phase_inv")
        if direct:
            cells.append(f"Xq{a} n{a} n{b} q{a} dd 0 phase_dff")
            probes.append(f"v(q{a})")
            continue
        inputs.append(source("en" + a, enable))
        cells.extend(
            [
                f"X{a} {taps(a)} bias 0 r{a} n{a} dd 0 dd 0 diff_ring_osc4",
                f"X{a}{b} {taps(a)} {taps(b)} serial clk en{a} k dd 0 rev1_edge",
                f"Xs{a} {a}p {a}n s{a} dd 0 phase_sense",
                f"Xq{a} s{a} s{b} q{a} dd 0 phase_dff",
                f"C{a} q{a} 0 4f",
            ]
        )
        probes.append(
            f"v(s{a}) v(q{a}) v({a}p) v({a}n) v(x{a}{b}.hi) v(x{a}{b}.lo) v(x{a}{b}.bias)"
        )
    if direct:
        # Each arrival captures whether its predecessor arrived first. A majority sets q.
        cells.append("""Xab qa qb neither1 dd 0 nr
Xbc qb qc neither2 dd 0 nr
Xca qc qa neither3 dd 0 nr
Xzero neither1 neither2 z dd 0 nr
Xinv z low dd 0 phase_inv
Xvote low neither3 q dd 0 nr
Cq q 0 12f""")
        probes.append("v(q)")
    pins = ["dd"] + [line.split()[1] for line in inputs]
    probes.extend(f"v({x}) i(V{x})" for x in pins)
    files = [f'.include "{f}"' for f in test.includes()[1:]]
    return f"""Three repelling rings
{test.env.setup()}
{chr(10).join(files + inputs + cells)}
.save {" ".join(probes)}
.tran {test.step}n {stop}n 0 {test.step}n
.control
set wr_singlescale
set numdgt=11
run
wrdata wave.txt {" ".join(probes)}
destroy $curplot
quit
.endc
.end
"""


def gaps(a: Wave, b: Wave) -> Wave:
    """Every full turn of A must contain exactly one rise of B."""
    indices = np.searchsorted(b, a)
    if len(a) < 5 or not np.all(np.diff(indices) == 1):
        return np.empty(0)
    return (b[indices[:-1]] - a[:-1]) * 360 / np.diff(a)


def rhythm(
    t: Wave, signals: Wave, threshold: float, start: float, end: float, swing: float
) -> dict[str, object]:
    """Score the same timing requirement before and after the three receivers."""
    edges = []
    for signal in signals.T:
        times = rising(t, signal, threshold)
        edges.append(times[(times >= start) & (times <= end)])
    offsets = [gaps(edges[j], edges[(j + 1) % 3]) for j in range(3)]
    result: dict[str, object] = {
        "rises": sum(map(len, edges)),
        "cycles": max(min(map(len, edges)) - 1, 0),
        "direction": "unresolved",
    }
    if not all(map(len, offsets)):
        return result
    periods = np.array([np.diff(z).mean() for z in edges])
    all_gaps = np.concatenate(offsets)
    err, direction = min(
        (float(np.max(abs(all_gaps - target))), rotation)
        for target, rotation in ((120, "ABC"), (240, "ACB"))
    )
    spread = float(max(np.ptp(x) for x in offsets))
    if swing < 0.6 or periods.max() / periods.min() > 1.01 or err > 15 or spread > 10:
        direction = "unresolved"
    result.update(
        period_ns=float(periods.mean()),
        worst_deg=err,
        spread_deg=spread,
        direction=direction,
        **{link + "_deg": float(x.mean()) for link, x in zip(LINKS, offsets, strict=True)},
    )
    return result


def score(test: Trial, wave: Wave) -> list[dict[str, object]]:
    t = wave[:, 0] * 1e9
    direct = test.topology == "direct"
    first = 5 if direct else 22
    spent = energy(wave, first, len(test.starts) * SLOT)
    watts = power(wave, first)
    dd = test.env.vdd
    rows = []
    for i, cue in enumerate(test.starts):
        begin, end = i * SLOT, (i + 1) * SLOT
        mid = (begin + end) / 2
        late = (t >= mid) & (t <= end)
        # For a cyclic A-B-C order two of the three comparisons must be true.
        a, b, c = cue
        expected = int((a < b) + (b < c) + (c < a) >= 2)
        nodes = wave[late, 1:first]
        bits = nodes if direct else nodes[:, 1::7]
        word = "".join("?" if (v := level(q, dd)) is None else str(v) for q in bits.T)
        cost = np.interp(end, t, spent) - np.interp(begin, t, spent)
        # Integrate the same 30 ns on all circuits, from first release to link enable.
        lo, hi = begin + 60, begin + 90
        grid = np.r_[lo, t[(t > lo) & (t < hi)], hi]
        released = np.trapezoid(np.interp(grid, t, watts), grid) * 1000
        row: dict[str, object] = dict(
            topology=test.topology,
            **test.env._asdict(),
            step_ns=test.step,
            start_ns=begin,
            a_ns=a,
            b_ns=b,
            c_ns=c,
            expected=expected,
            readers=word[:3],
            bit=word[3] if direct else word[0],
            correct=word[-1] == str(expected) if direct else word == str(expected) * 3,
            pJ=float(cost),
            release_pJ=float(released),
            cycles=None,
            period_ns=None,
            swing_V=None,
            ab_deg=None,
            bc_deg=None,
            ca_deg=None,
            worst_deg=None,
            spread_deg=None,
            direction=None,
            rises=None,
            analog_rises=None,
            analog_cycles=None,
            analog_worst_deg=None,
            analog_direction=None,
        )
        rows.append(row)
        if direct:
            continue
        if not (np.min(nodes[:, 4::7]) > 0.9 * dd and np.max(nodes[:, 5::7]) < 0.1 * dd):
            raise ValueError("Edge write failed")
        for k, drive in enumerate(nodes[:, 6::7].T):
            on = test.topology == "triangle" or (test.topology == "path" and k != 2)
            if np.max(abs(drive - (0.74 if on else 0))) > 0.04:
                raise ValueError("Unexpected coupling bias")
        swing = float(np.ptp(nodes[:, 2::7] - nodes[:, 3::7], axis=0).min())
        raw = rhythm(t, wave[:, 3:first:7] - wave[:, 4:first:7], 0, mid, end, swing)
        sensed = rhythm(t, wave[:, 1:first:7], dd / 2, mid, end, swing)
        row.update(sensed)
        row.update(
            swing_V=swing,
            analog_rises=raw["rises"],
            analog_cycles=raw["cycles"],
            analog_worst_deg=raw.get("worst_deg"),
            analog_direction=raw["direction"],
        )
    return rows


def run(test: Trial) -> list[dict[str, object]]:
    with TemporaryDirectory() as tmp:
        w = np.array(simulate(Path(tmp), deck(test), *test.includes()))
    return score(test, w)


def suite(name: str) -> list[Trial]:
    if name == "causal":
        return [Trial(m, starts=(cue,)) for m in CIRCUITS for cue in C_ONLY]
    pair: tuple[Topology, ...] = ("triangle", "direct")
    if name == "controls":
        return [Trial(m) for m in pair] + [Trial("path"), Trial("off")]
    if name == "fine":
        return [Trial(m, step=0.175) for m in pair]
    if name == "stress":
        # Nominal controls, then the two extremes and one mismatch draw per setting.
        extra = (
            Corner("ss", 85, 1.71),
            Corner("ff", -40, 1.89),
            Corner("tt_mm", seed=1),
            Corner("ss_mm", 85, 1.71, 1),
            Corner("ff_mm", -40, 1.89, 1),
        )
        return suite("controls") + [Trial(m, e) for e in extra for m in pair] + suite("fine")
    raise ValueError(name)


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("suite", choices=("controls", "stress", "fine", "causal"))
    cli.add_argument("--jobs", type=int, default=1)
    args = cli.parse_args()
    tests = suite(args.suite)
    with ProcessPoolExecutor(args.jobs) as pool:
        for i, rows in enumerate(pool.map(run, tests)):
            if i == 0:
                writer = csv.DictWriter(sys.stdout, fieldnames=list(rows[0]), lineterminator="\n")
                writer.writeheader()
            writer.writerows(rows)
            sys.stdout.flush()


if __name__ == "__main__":
    main()
