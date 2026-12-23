"""Reproduce the pulse timer rejection. No circuit or SPICE model needed for 'digits'."""

import argparse
import csv
import sys
from concurrent.futures import ProcessPoolExecutor
from itertools import pairwise, product
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import NamedTuple

import numpy as np
from numpy.typing import NDArray
from pvt import CORNERS, Corner, Wave, energy, level, rising, source
from run_sky130 import SPICE, simulate

sys.path.insert(0, str(SPICE.parent / "sim"))
from learn import Float, Labels, corpus

Pulses = NDArray[np.int8]
Bits = NDArray[np.bool_]
Record = dict[str, object]


def events(x: Float) -> Pulses:
    change = np.diff(np.rint(16 * x).clip(-128, 127).astype(int))
    return (change >= 16).astype(np.int8) - (change <= -16).astype(np.int8)


def gaps(signals: Pulses) -> Bits:
    """Index by example, first pulse polarity (up=0), and gap in sample intervals."""
    lag = np.zeros((len(signals), 2, signals.shape[1]), bool)
    for i, row in enumerate(signals):
        for a, b in pairwise(np.flatnonzero(row)):
            if row[a] != row[b]:
                lag[i, int(row[a] < 0), b - a] = True
    return lag


class Rule(NamedTuple):
    down: int
    half: int
    tap: int

    def predict(self, lag: Bits, mode: str = "ring") -> Bits:
        first = 1 + int(self.tap * self.half / 3 + 0.25)
        offset = np.arange(lag.shape[-1]) - first
        match mode:
            case "ring":
                accept = offset % (2 * self.half) < self.half
            case "once":
                accept = (offset >= 0) & (offset < self.half)
            case "late":
                accept = offset >= 0
            case _:
                raise ValueError(mode)
        return np.asarray(lag[:, self.down, :][:, accept].any(axis=1))


def choose_rules(fit: Bits, labels: Labels) -> list[Rule]:
    """Choose one periodic detector per label on training data only."""
    rules = [Rule(*x) for x in product((0, 1), range(2, 11), range(1, 4))]
    pred = np.array([r.predict(fit) for r in rules])
    selected = []
    for d in range(10):
        target = labels == d
        margin = pred[:, target].mean(1) - pred[:, ~target].mean(1)
        selected.append(rules[margin.argmax()])
    return selected


def digits() -> list[Record]:
    (train, labels), _, (test, y) = corpus()
    holdout = gaps(events(test))
    results: list[Record] = []
    for d, r in enumerate(choose_rules(gaps(events(train)), labels)):
        for mode in ("ring", "once", "late"):
            yes = r.predict(holdout, mode)
            tp, fp = int(yes[y == d].sum()), int(yes[y != d].sum())
            balanced = (yes[y == d].mean() + 1 - yes[y != d].mean()) / 2
            results.append(
                dict(
                    digit=d,
                    **r._asdict(),
                    mode=mode,
                    positives=int((y == d).sum()),
                    tp=tp,
                    fp=fp,
                    precision=tp / (tp + fp) if tp + fp else None,
                    balanced=balanced,
                )
            )
    return results


def patterns(outputs: tuple[int, ...] = (0, 6)) -> list[Record]:
    """A fixed decoder must assign the same label to every input with identical bits."""
    (train, labels), _, (test, y) = corpus()
    fit = gaps(events(train))
    rules = choose_rules(fit, labels)

    def code(lag: Bits) -> Bits:
        return np.column_stack([rules[d].predict(lag) for d in outputs])

    trained, held = code(fit), code(gaps(events(test)))
    rows: list[Record] = []
    for word in np.unique(held, axis=0):
        group = labels[(trained == word).all(axis=1)]
        pick = np.bincount(group if len(group) else labels, minlength=10).argmax()
        counts = np.bincount(y[(held == word).all(axis=1)], minlength=10)
        rows.append(
            dict(
                bits="".join(word.astype(int).astype(str)),
                **{str(d): int(n) for d, n in enumerate(counts)},
                train_count=len(group),
                trained_label=pick,
                correct=counts[pick],
                upper_bound=counts.max(),
            )
        )
    return rows


def probe() -> Pulses:
    up = np.zeros((10, 11), np.int8)
    up[:, 0] = 1
    up[:, 1:] = -np.eye(10, dtype=np.int8)
    return np.vstack([up, -up])


def deck(mode: str, inputs: Pulses, env: Corner, step: float) -> str:
    frame = 30 if inputs.shape[1] == 11 else 84
    base = frame * np.arange(len(inputs))
    t = base[:, None] + 2 * np.arange(inputs.shape[1]) + 3
    dd = env.vdd

    def pulse(pin: str, starts: Wave, width: float) -> str:
        return source(
            pin,
            [(0.0, 0.0)]
            + [
                (t0 + dt, v)
                for t0 in starts
                for dt, v in [(0, 0), (0.05, dd), (width, dd), (width + 0.05, 0)]
            ],
        )

    reset = source(
        "r",
        [(0, dd), (0.8, dd), (0.85, 0)]
        + [
            (k + frame + dt, v)
            for k in base
            for dt, v in [(-2, 0), (-1.95, dd), (0.8, dd), (0.85, 0)]
        ],
    )
    extra = ""
    timer = "Xring en off tap b4 dd 0 clock"
    if mode == "counter":
        # Gate the source BEFORE the first receiver. No edges at all on an idle frame.
        ticks = base[:, None] + 2 * np.arange((frame - 6) // 2) + 4.1
        active = np.maximum.accumulate(inputs != 0, axis=1)
        keep = np.pad(active, ((0, 0), (0, ticks.shape[1] - active.shape[1])), mode="edge")
        timer = pulse("clk", ticks[keep], 0.52) + "\nXcount clk off tap dd 0 counter"
        extra = "v(clk) i(Vclk)"
    elif mode == "once":
        timer += """
Xct b4 lastb dd 0 phase_inv
Xlast lastb tap finish dd 0 nr
Xsn finish r regular dd 0 nr
Xsp regular done dd 0 phase_inv"""
    elif mode != "ring":
        raise ValueError(mode)
    return f"""Frozen pulse-gap test
{env.setup()}
.param len={2.45 if mode == "once" else 2.5} pw={1.45 if mode == "once" else 1.5}
.include "turns.spice"
.include "gap_cells.spice"
{pulse("u", t[inputs > 0], 0.48)}
{pulse("d", t[inputs < 0], 0.48)}
{reset}
Xseen blank {"done" if mode == "once" else "r"} seen dd 0 nr
{timer}
.tran {step}n {frame * len(inputs)}n 0 {step}n
.control
set wr_singlescale
set numdgt=11
run
wrdata wave.txt v(en) v(tap) v(six) v(bit) v(dd) i(Vdd) v(u) i(Vu) v(d) i(Vd) v(r) i(Vr) {extra}
destroy $curplot
quit
.endc
.end
"""


class Run(NamedTuple):
    mode: str
    env: Corner
    step: float = 0.09
    batch: int = -1

    def inputs(self) -> Pulses:
        if self.batch < 0:
            return probe()
        x, _ = corpus()[2]
        return events(x[sample()[self.batch * 10 : self.batch * 10 + 10]])


def sample() -> NDArray[np.int64]:
    y = corpus()[2][1]
    rng = np.random.default_rng(13)
    return np.sort(
        np.hstack([rng.choice(np.flatnonzero(y == d), 10, replace=False) for d in range(10)])
    )


def run(job: Run) -> list[Record]:
    inputs = job.inputs()
    with TemporaryDirectory() as tmp:
        wave = np.array(
            simulate(
                Path(tmp),
                deck(job.mode, inputs, job.env, job.step),
                "phase_io.spice",
                "turns.spice",
                "gap_cells.spice",
            )
        )
    return score(job, inputs, wave)


def score(job: Run, inputs: Pulses, wave: Wave) -> list[Record]:
    mode, env, step, batch = job
    frame = 30 if batch < 0 else 84
    t = wave[:, 0] * 1e9
    spent = energy(wave, 5, frame * len(inputs))
    bits = []
    clock = rising(t, wave[:, 13], env.vdd / 2) if mode == "counter" else None
    for i, s in enumerate(inputs):
        start = i * frame
        grid = start + 2 * np.arange(len(s))
        for col, high in ((7, s > 0), (9, s < 0)):
            np.testing.assert_allclose(
                np.interp(grid + 3.25, t, wave[:, col]), env.vdd * high, atol=1e-6
            )
        if clock is not None:
            # Count every rising edge, including any extra pulses between sample times.
            ticks = clock[(clock >= start) & (clock < start + frame)]
            sent = np.flatnonzero(s)
            first = int(sent[0]) if len(sent) else len(s)
            wanted = start + 4.125 + 2 * np.arange(first, (frame - 6) // 2)
            np.testing.assert_allclose(ticks, wanted, atol=1e-5, rtol=0)
        lo, hi = start + frame - 4.2, start + frame - 2.2
        v = np.vstack(
            [
                wave[(t >= lo) & (t <= hi), 3:5],
                np.column_stack([np.interp([lo, hi], t, wave[:, k]) for k in (3, 4)]),
            ]
        )
        bits.append("".join("?" if (b := level(c, env.vdd)) is None else str(b) for c in v.T[::-1]))
    if batch < 0:
        up, down = [
            "".join(s[k] if s[1 - k] == "0" else "!" for s in bits[10 * k : 10 * k + 10])
            for k in (0, 1)
        ]
        return [
            dict(
                mode=mode,
                **env._asdict(),
                step_ns=step,
                up=up,
                down=down,
                passed=up == down == "0001111100",
            )
        ]
    _, y = corpus()[2]
    indices = sample()[batch * 10 : batch * 10 + 10]
    lag = gaps(inputs)
    expected = np.column_stack([Rule(d, 5, 2).predict(lag) for d in (0, 1)])
    pj = np.diff(np.interp(frame * np.arange(len(inputs) + 1), t, spent))
    return [
        {
            "mode": mode,
            "step_ns": step,
            "index": j,
            "digit": y[j],
            "pulses": np.count_nonzero(inputs[i]),
            "expected": "".join(str(int(b)) for b in expected[i]),
            "observed": bits[i],
            "pJ": pj[i],
        }
        for i, j in enumerate(indices)
    ]


def suite(name: str) -> list[Run]:
    modes = ("ring", "counter")
    if name == "gaps":
        return suite("stress") + suite("fine")
    if name == "stress":
        return [Run(m, c) for c in CORNERS for m in (*modes, "once")]
    if name == "fine":
        return [Run(m, Corner(c), 0.045) for c in ("tt", "ss", "ff") for m in modes]
    if name == "energy":
        return [Run(m, Corner(), batch=i) for i in range(10) for m in modes]
    raise ValueError(name)


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        "suite", choices=("digits", "patterns", "all_patterns", "gaps", "stress", "fine", "energy")
    )
    cli.add_argument("--jobs", type=int, default=1)
    args = cli.parse_args()
    if args.suite == "digits":
        rows = digits()
    elif args.suite == "patterns":
        rows = patterns()
    elif args.suite == "all_patterns":
        rows = patterns(tuple(range(10)))
    else:
        jobs = suite(args.suite)
        with ProcessPoolExecutor(args.jobs) as pool:
            rows = [r for data in pool.map(run, jobs) for r in data]
    writer = csv.DictWriter(sys.stdout, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)


if __name__ == "__main__":
    main()
