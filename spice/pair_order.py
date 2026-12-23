"""Compare two voltages by their order or by how close they are."""

import argparse
import csv
import sys
from concurrent.futures import ProcessPoolExecutor
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Literal, NamedTuple

import numpy as np
from pvt import PVT, Corner, Wave, energy, level, rising, source
from run_sky130 import SPICE, simulate

Circuit = Literal["both", "ab", "ba", "off", "direct"]
CIRCUITS: tuple[Circuit, ...] = ("both", "ab", "ba", "off", "direct")
SLOT = 600
WRITE = 100
RANGE = (16, -4, -32, 48, 8, -24, -64, 4, 32, -48, -8, 24, 64, -16)
DISTANCE = (-7, 41, 0, 21, -55)


class Trial(NamedTuple):
    circuit: Circuit
    env: Corner = Corner()
    common: int = 720  # millivolts
    differences: tuple[int, ...] = (8, -24, -8, 24)
    reverse: bool = False
    step: float = 0.35
    task: Literal["order", "close"] = "order"

    def schedule(self) -> list[tuple[int, int, int]]:
        """Start time (ns), sign stored in the edge, A minus B (mV)."""
        differences = self.differences[::-1] if self.reverse else self.differences
        block = WRITE + SLOT * len(differences)
        return [
            (i * block + WRITE + j * SLOT, sign, dv)
            for i, sign in enumerate((1, -1))
            for j, dv in enumerate(differences)
        ]


def deck(test: Trial) -> str:
    events = test.schedule()
    dd = test.env.vdd
    end = events[-1][0] + SLOT
    block = end // 2

    def voltage(name: str, polarity: int) -> str:
        points = [(0.0, test.common / 1000)]
        for t, _, dv in events:
            points += [
                (t, points[-1][1]),
                (t + 2, (test.common + polarity * dv / 2) / 1000),
            ]
        return source(name, points)

    def clock(name: str, starts: list[int], width: int) -> str:
        return source(
            name,
            [(0.0, 0.0)]
            + [
                (t + k, v)
                for t in starts
                for k, v in [(0, 0), (0.5, dd), (width, dd), (width + 0.5, 0)]
            ],
        )

    # Shift 01, play all inputs, then shift 10 on the same powered circuit.
    serial = source("serial", [(0, 0), (33, 0), (33.5, dd), (block + 33, dd), (block + 33.5, 0)])
    clk = clock("clk", [12, 45, block + 12, block + 45], 8)
    inputs = [serial, clk, voltage("a", 1), voltage("b", -1)]
    if test.circuit == "direct":
        inputs += [
            clock("ck", [t + 110 for t, _, _ in events], 100),
            clock("sample", [t + 175 for t, _, _ in events], 10),
        ]
        if test.task == "close":
            # Two skewed input pairs test opposite limits. No serial logic is needed.
            inputs = inputs[2:]
            circuit = """.include "turns.spice"
.include "strongarm.spice"
Xup a b ck pos posb dd 0 sense wa=4 wb=8.5
Xdn b a ck neg negb dd 0 sense wa=4 wb=8.5
Xboth pos neg d dd 0 nr
Xread d sample q dd 0 phase_dff"""
            observed = "v(q) v(xup.x) v(xdn.x) v(pos) v(neg)"
        else:
            circuit = """.include "strongarm.spice"
Xlo serial clk lo dd 0 phase_dff
Xhi lo clk hi dd 0 phase_dff
Xs a b ck pos neg dd 0 sense
Xpick pos neg hi d dd 0 phase_mux
Xread d sample q dd 0 phase_dff"""
            observed = "v(q) v(hi) v(lo) v(pos) v(neg)"
    else:
        edge = (SPICE / "rev1_edge.spice").read_text()
        for direction in ("ab", "ba"):
            if test.circuit not in ("both", direction):
                # Cut only the tail bias. Keep the physical load on both rings.
                (row,) = [x for x in edge.splitlines() if x.startswith("X" + direction + " ")]
                if " bias " not in row:
                    raise ValueError("Unexpected injector pin order")
                edge = edge.replace(row, row.replace(" bias ", " vss "))
        a, b = (65, 55) if test.reverse else (55, 65)
        inputs += [
            "Vk k 0 .74",
            source("ra", [(0, dd), (a, dd), (a + 1, 0)]),
            source("rb", [(0, dd), (b, dd), (b + 1, 0)]),
            source(
                "apply",
                [
                    (0, 0),
                    (80, 0),
                    (81, dd),
                    (block, dd),
                    (block + 1, 0),
                    (block + 80, 0),
                    (block + 81, dd),
                ],
            ),
        ]
        reader = "Xread sa sb q dd 0 phase_dff"
        if test.task == "close":
            # Observe only the second half of each slot. No information about the inputs.
            points = [(0.0, dd)]
            for t, _, _ in events:
                mid, stop = t + SLOT // 2, t + SLOT
                points.extend([(mid, dd), (mid + 0.5, 0), (stop, 0), (stop + 0.5, dd)])
            inputs.append(source("clear", points))
            reader = '.include "turns.spice"\nXturn sa sb clear q dd 0 turns'
        circuit = f""".include "cells.spice"
{edge}
Xna ra na dd 0 phase_inv
Xnb rb nb dd 0 phase_inv
Xa ap an aqp aqn a 0 ra na dd 0 dd 0 diff_ring_osc4
Xb bp bn bqp bqn b 0 rb nb dd 0 dd 0 diff_ring_osc4
Xe ap an aqp aqn bp bn bqp bqn serial clk apply k dd 0 rev1_edge
Xs1 ap an sa dd 0 phase_sense
Xs2 bp bn sb dd 0 phase_sense
{reader}"""
        observed = "v(q) v(xe.hi) v(xe.lo) v(sa) v(sb) v(ap,an) v(bp,bn) v(xe.bias)"
    pins = ["dd"] + [line.split()[1] for line in inputs]
    save = " ".join(f"v({name}) i(V{name})" for name in pins)
    probes = observed.replace("v(ap,an) v(bp,bn)", "v(ap) v(an) v(bp) v(bn)")
    return f"""Writable voltage comparison, {test.circuit}
{test.env.setup()}
{chr(10).join(inputs)}
{circuit}
Cq q 0 4f
.save {probes} {save}
.tran {test.step}n {end}n 0 {test.step}n
.control
set wr_singlescale
set numdgt=11
run
wrdata wave.txt {observed} {save}
destroy $curplot
quit
.endc
.end
"""


def alternation(a: Wave, b: Wave) -> tuple[bool, float | None]:
    """Ideal edge order, independent of the stored bit. Ties have no resolvable order."""
    if min(len(a), len(b)) < 2:
        return False, None
    times = np.concatenate((a, b))
    order = np.argsort(times)
    smallest = float(np.diff(times[order]).min())
    from_a = order < len(a)
    return smallest > 0 and bool(np.all(from_a[:-1] != from_a[1:])), smallest


def phase(a: Wave, b: Wave) -> tuple[float, float, float, float] | None:
    """Mean periods and unwrapped phase span over B edges bracketed by A edges."""
    if min(len(a), len(b)) < 3:
        return None
    tb = b[(b >= a[0]) & (b <= a[-1])]
    if len(tb) < 3:
        return None
    cycles = np.interp(tb, a, np.arange(len(a)))
    offsets = cycles - np.arange(len(tb))
    return (
        float(np.diff(tb).mean() / np.diff(cycles).mean()),
        float(np.diff(tb).mean()),
        float(np.ptp(offsets) * 360),
        float(((np.mean(offsets) + 0.5) % 1 - 0.5) * 360),
    )


def score(test: Trial, wave: Wave) -> list[dict[str, object]]:
    events = test.schedule()
    direct = test.circuit == "direct"
    match = test.task == "close"
    first = 6 if direct else 9
    a_pin = first + (2 if direct and match else 6)
    spent = energy(wave, first, events[-1][0] + SLOT)
    t, q, hi, lo = wave[:, :4].T
    t = t * 1e9
    dd = test.env.vdd
    results = []
    prev = 0.0
    for start, sign, dv in events:
        end = start + SLOT
        late = (t >= start + SLOT // 2) & (t <= end)
        for col, volts in (
            (a_pin, (test.common + dv / 2) / 1000),
            (a_pin + 2, (test.common - dv / 2) / 1000),
        ):
            if not np.allclose(wave[late, col], volts, rtol=0, atol=1e-8):
                raise ValueError("Wrong voltage on input pin")
        if not (direct and match) and not (
            np.all(abs(hi[late] - dd * (sign < 0)) < 0.1 * dd)
            and np.all(abs(lo[late] - dd * (sign > 0)) < 0.1 * dd)
        ):
            raise ValueError("Serial write failed")
        close = abs(dv) <= 32
        expected = int(close) if match else int(sign * dv > 0) if dv else None

        # The decision is the actual stored bit throughout the final 10 ns.
        final = np.r_[q[(t >= end - 10) & (t <= end)], np.interp([end - 10, end], t, q)]
        # Stability is an offline diagnostic, independent of the physical answer.
        tail = np.r_[q[late], np.interp([start + SLOT // 2, end], t, q)]
        steady = level(tail, dd) is not None
        used = float(np.interp(end, t, spent))
        row: dict[str, object] = dict(
            task=test.task,
            circuit=test.circuit,
            **test.env._asdict(),
            common_mV=test.common,
            reverse=test.reverse,
            step_ns=test.step,
            start_ns=start,
            sign=sign,
            delta_mV=dv,
            expected=expected,
            q_min_V=float(final.min()),
            q_max_V=float(final.max()),
            correct=level(final, dd) == expected if expected is not None else None,
            steady=steady,
            close_correct=steady == close if not match else None,
            pJ=used - prev,
            write_pJ=float(np.interp(start, t, spent)) - prev,
            period_a_ns=None,
            period_b_ns=None,
            span_deg=None,
            phase_deg=None,
            reads=None,
            locked=None,
            all_reads=None,
            alternating=None,
            separation_ns=None,
            sensed_a=None,
            sensed_b=None,
            analog_a=None,
            analog_b=None,
            analog_alternating=None,
        )
        prev = used
        if not direct:
            # The first B edge can be just before the first late A edge.
            slot = (t >= start) & (t <= end)
            a = rising(t[slot], wave[slot, 4], 0.5 * dd)
            b = rising(t[late], wave[late, 5], 0.5 * dd)
            ap, bp, bias = wave[late, 6:first].T
            lock = phase(a, b)
            valid = False
            if lock is not None:
                ta, tb, span, angle = lock
                row.update(period_a_ns=ta, period_b_ns=tb, span_deg=span, phase_deg=angle)
                valid = (
                    abs(ta / tb - 1) <= 0.01
                    and span <= 10
                    and min(np.ptp(ap), np.ptp(bp)) >= 0.6
                    and np.min(bias) > 0.70
                )
            reads = np.interp(b[b <= end - 3] + 3, t, q)
            late_a = a[a >= start + SLOT // 2]
            alternate, separation = alternation(late_a, b)
            # A flat receiver can leave a seemingly correct zero even while its ring is running.
            raw_a, raw_b = (rising(t[late], v, 0.0) for v in (ap, bp))
            row.update(
                reads=len(reads),
                locked=bool(valid),
                all_reads=level(reads, dd) == expected if dv and not match else None,
                alternating=alternate,
                separation_ns=separation,
                sensed_a=len(late_a),
                sensed_b=len(b),
                analog_a=len(raw_a),
                analog_b=len(raw_b),
                analog_alternating=alternation(raw_a, raw_b)[0],
            )
        results.append(row)
    return results


def includes(test: Trial) -> tuple[str, ...]:
    files = ("phase_io.spice", "strongarm.spice" if test.circuit == "direct" else "cells.spice")
    return (*files, "turns.spice") if test.task == "close" else files


def run(test: Trial) -> list[dict[str, object]]:
    with TemporaryDirectory() as tmp:
        wave = np.array(simulate(Path(tmp), deck(test), *includes(test)))
    return score(test, wave)


def suite(name: str) -> list[Trial]:
    if name == "match":
        tests = [
            Trial(circuit=m, env=c, differences=DISTANCE, task="close")
            for c in PVT
            for m in ("both", "direct")
        ]
        tests += [Trial(m, differences=DISTANCE, task="close") for m in ("ab", "ba", "off")]
    elif name == "range":
        tests = [
            Trial(m, common=v, differences=RANGE) for v, m in product((720, 680, 760), CIRCUITS)
        ]
    elif name == "match_fine":
        tests = [
            Trial(m, c, differences=DISTANCE, task="close", step=0.175)
            for c in (Corner(), Corner("ss", 85, 1.71), Corner("ff", -40, 1.89))
            for m in ("both", "direct")
        ]
        tests += [
            Trial(m, differences=DISTANCE, task="close", step=0.0875) for m in ("both", "direct")
        ]
    elif name == "fine":
        tests = [
            Trial(m, reverse=r, step=h)
            for r, h, m in product((False, True), (0.175, 0.35), CIRCUITS)
        ]
        # The first programming interval is sensitive to the time step.
        tests += [Trial("direct", step=h) for h in (0.0875, 0.04375, 0.021875)]
        tests.append(Trial("both", step=0.0875))
    elif name == "smoke":
        tests = [Trial(m) for m in CIRCUITS]
    else:
        raise ValueError(name)
    return tests


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("suite", choices=("smoke", "range", "match_fine", "fine", "match"))
    cli.add_argument("--jobs", type=int, default=1)
    args = cli.parse_args()
    tests = suite(args.suite)
    with ProcessPoolExecutor(args.jobs) as pool:
        for i, rows in enumerate(pool.map(run, tests)):
            if not i:
                writer = csv.DictWriter(sys.stdout, fieldnames=list(rows[0]), lineterminator="\n")
                writer.writeheader()
            writer.writerows(rows)
            sys.stdout.flush()


if __name__ == "__main__":
    main()
