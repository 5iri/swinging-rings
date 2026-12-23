#!/usr/bin/env python3
"""Test four oscillators and their stored output on a fully connected square."""

import argparse
import json
import shutil
import tempfile
from itertools import combinations
from pathlib import Path

import numpy as np
from layout_wave import LIB, fft_freq, load, record, uniform

OUT = Path(__file__).resolve().parent
DUT = OUT.parent / "layout/target_tile2x2_lvs.spice"
T_END_NS = 2500.0
STEP_NS = 0.5
MEAS_START_NS = 1800.0
PAIRS = list(combinations(range(4), 2))


def build_deck(task: str, temp: float, corner: str, outdir: Path) -> None:
    shutil.copyfile(DUT, outdir / "dut.spice")
    code = -1 if task == "maxcut" else 1
    enp, enn = ("0", "1.8") if code == -1 else ("1.8", "0")
    deck = f"""* target 2x2 {task} T={temp}C
.lib "{LIB}" {corner}
.option scale=1u
.temp {temp:g}
.include "dut.spice"
Vdd vdd 0 PWL(0n 0 5n 1.8)
Vss vss 0 0
Vbias vbias 0 PWL(0n 0 5n 0.72)
Vshdc vshil_dc 0 0
Vvk vk_bias 0 PWL(0n 0 200n 0 210n 0.72)
Vrst rst 0 PWL(0n 1.8 200n 1.8 201n 0)
Brstb rstb 0 V=1.8-v(rst)
Vrqp ref_qp 0 PWL(0n 0 5n 1.2)
Vrqn ref_qn 0 PWL(0n 0 5n 0.6)
Vrefclk ref_clk 0 0
Vclk dff_clk 0 PULSE(0 1.8 500n 1n 1n 50n 100n)
Venp0 enp0 0 {enp}
Venn0 enn0 0 {enn}
Venp1 enp1 0 {enp}
Venn1 enn1 0 {enn}
Venp2 enp2 0 {enp}
Venn2 enn2 0 {enn}
Venp3 enp3 0 {enp}
Venn3 enn3 0 {enn}
Venp4 enp4 0 {enp}
Venn4 enn4 0 {enn}
Venp5 enp5 0 {enp}
Venn5 enn5 0 {enn}
Ikick 0 xDUT.n00_p PULSE(0 2u 212n 0.5n 0.5n 4n 100u)
Xdut vdd vss vbias vshil_dc vk_bias enp0 enn0 enp1 enn1 enp2 enn2 enp3 enn3 enp4 enn4 enp5 enn5 rst rstb ref_qp ref_qn ref_clk dff_clk q0 q0n q1 q1n q2 q2n q3 q3n shil_wave target_tile2x2
Cq0 q0 vss 4f
Cq1 q1 vss 4f
Cq2 q2 vss 4f
Cq3 q3 vss 4f
.tran {STEP_NS:g}n {T_END_NS:g}n uic
.control
run
set wr_singlescale
wrdata wave.dat v(xdut.n00_p,xdut.n00_n) v(xdut.n00_qp,xdut.n00_qn) v(xdut.n10_p,xdut.n10_n) v(xdut.n10_qp,xdut.n10_qn) v(xdut.n01_p,xdut.n01_n) v(xdut.n01_qp,xdut.n01_qn) v(xdut.n11_p,xdut.n11_n) v(xdut.n11_qp,xdut.n11_qn) v(q0) v(q1) v(q2) v(q3) i(Vdd)
quit 0
.endc
.end
"""
    (outdir / "bench.spice").write_text(deck)


def analyze(wave_path: Path, task: str) -> dict[str, object]:
    data = load(wave_path, 14, T_END_NS)
    sample = uniform(data, MEAS_START_NS, T_END_NS)
    signals = sample[:, 1:9:2].T
    freqs = [fft_freq(sample[:, 0], v)[0] / 1e6 for v in signals]
    centered = signals - signals.mean(axis=1, keepdims=True)
    norm = np.linalg.norm(centered, axis=1, keepdims=True)
    z = np.divide(centered, norm, out=np.zeros_like(centered), where=norm > 0)
    corr = z @ z.T

    # Each cut must be one consistent assignment. Count only its crossing edges.
    def cuts(pair: tuple[int, int]) -> int:
        return sum(1 for i, j in PAIRS if (i in pair) != (j in pair) and corr[i, j] < 0)

    a = max(((0, k) for k in range(1, 4)), key=cuts)
    b = sorted(set(range(4)) - set(a))
    negative = cuts(a)
    active = bool(np.all(np.var(signals, axis=1) >= 0.10))
    if task == "ferro":
        count = sum(1 for i, j in PAIRS if corr[i, j] > 0.8)
        ok = count == 6
        score = f"{count}/6 in-phase"
    elif task == "maxcut":
        ok = all((1 if (i in a) == (j in a) else -1) * corr[i, j] > 0.8 for i, j in PAIRS)
        score = f"{negative}/4 negative across {list(a)} vs {b}"
    else:
        raise ValueError(f"unknown task {task}")

    # Seven complete low-clock holds in the measurement window. A divided
    # graph can have several optimal answers, so score each actual read first.
    time = data[:, 0] * 1e9
    words = []
    values = []
    partitions = set()
    for end in range(int(MEAS_START_NS) + 100, int(T_END_NS) + 1, 100):
        hold = data[(time >= end - 40) & (time < end - 5), 9:13]
        if not len(hold):
            raise ValueError("missing register hold")
        bits = [1 if v.min() >= 1.62 else 0 if v.max() <= 0.18 else None for v in hold.T]
        words.append(bits)
        high = [i for i, bit in enumerate(bits) if bit == 1]
        values.append(None if None in bits else len(high) * (4 - len(high)))
        if None not in bits:
            # A global flip leaves the group containing ring 0 unchanged.
            partitions.add(tuple(i for i, bit in enumerate(bits) if bit == bits[0]))
    goal = 4 if task == "maxcut" else 0
    correct = values.count(goal)
    digital = correct == len(words)
    analog = bool(active and ok)
    score += f", phase groups {'pass' if analog else 'fail'}, optimal reads {correct}/{len(words)}"
    score += f", distinct partitions {len(partitions)}"
    return dict(
        freqs_MHz=[round(f, 2) for f in freqs],
        corr=corr.round(3).tolist(),
        best_cut=negative,
        groups=[list(a), b] if negative else None,
        dff_bits=words[-1],
        reads=words,
        cut_sizes=values,
        Vpp=np.ptp(signals, axis=1).round(4).tolist(),
        V2=np.mean(signals**2, axis=1).round(4).tolist(),
        P_uW=round(float(-sample[:, 13].mean() * 1.8e6), 1),
        pass_analog=analog,
        pass_dff=digital,
        partitions=len(partitions),
        passed=analog and digital and (task == "ferro" or partitions == {a}),
        score=score,
    )


def run_one(task: str, temp: float, corner: str = "tt") -> dict[str, object]:
    with tempfile.TemporaryDirectory(prefix="tgt_") as folder:
        td = Path(folder)
        build_deck(task, temp, corner, td)
        return dict(task=task, temp=temp, ok=True, **analyze(record(td), task))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", type=Path, default=OUT / "target_tile2x2_results.json")
    args = ap.parse_args()
    results = []
    for temp in (-40.0, 27.0, 85.0):
        for task in ("ferro", "maxcut"):
            try:
                row = run_one(task, temp)
            except (OSError, RuntimeError, ValueError) as exc:
                row = dict(task=task, temp=temp, ok=False, err=str(exc))
            print(
                task,
                temp,
                row.get("score", row.get("err")),
                "joint pass",
                row.get("passed"),
                flush=True,
            )
            results.append(row)
    args.out.write_text(json.dumps(results, indent=2, allow_nan=False) + "\n")
    if any(not r["ok"] for r in results):
        return 2
    return int(not all(r["passed"] for r in results))


if __name__ == "__main__":
    raise SystemExit(main())
