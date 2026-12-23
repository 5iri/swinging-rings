"""Recompute holdover comparisons and the interactive chart from named trials."""

import argparse
import json
from collections.abc import Sequence
from dataclasses import replace
from itertools import pairwise
from pathlib import Path
from statistics import fmean

from pulse_clock import phase_words
from speed import GAP, WARMUP, Case, Measurement, cases, clocks, slots
from timing import DRIFTS
from tracking import PERIOD, rmse


def errors(edges: Sequence[float], c: Case) -> list[float]:
    return [t-y for t, y in zip(edges, clocks(c)[1], strict=True)]


def digital_edges(c: Case, positions: int) -> list[float]:
    """Keep input resolution and arithmetic fixed. Vary only the ideal output grid."""
    if positions < 1 or 1024 % positions:
        raise ValueError("output step must divide a turn into equal 10-bit intervals")
    ticks, _ = clocks(c)
    codes = [round((t - WARMUP - i*PERIOD)*32/PERIOD) for i, t in enumerate(ticks)]
    step = 1024 // positions
    return [WARMUP + PERIOD*(i + ((word + step//2)//step)/positions)
            for i, word in enumerate(phase_words(codes)[-GAP:], len(ticks))]


def compare(name: str, misses: list[list[float]]) -> list[float]:
    rms = [rmse(column) for column in zip(*misses, strict=True)]
    spacing = rmse([y-x for row in misses for x, y in pairwise(row)])
    print(f"{name:22} {len(misses):3}   {rms[0]:6.3f} {rms[-1]:6.3f} {rmse(rms):6.3f} {spacing:7.4f}"
          f"   {sum(abs(e[-1]) <= 1 for e in misses):3} within 1 ns at tick 8")
    return [round(x, 6) for x in (rms[0], rms[-1], spacing)]


def read(root: Path, group: str) -> dict[Case, Measurement]:
    result = {}
    for i, c in enumerate(cases()[group]):
        folder = root / f"{group}-{i:03}"
        info = json.loads((folder / "result.json").read_text())
        if Case(**info.pop("case")) != c or info.pop("truth") != clocks(c)[1]:
            raise ValueError(f"unexpected test in {folder}")
        result[c] = Measurement(**info)
    return result


def chart(root: Path) -> dict[str, list[dict[str, float | list[float]]]]:
    """All three interventions at each speed must start with identical waveforms."""
    series: dict[str, list[dict[str, float | list[float]]]] = {}
    baseline: dict[float, list[bytes]] = {}
    for i, (c, m) in enumerate(read(root, "charge").items()):
        end = clocks(c)[0][-1] + 25
        with (root / f"charge-{i:03}/wave.txt").open("rb") as f:
            prefix = [line for line in f if float(line.split()[0])*1e9 <= end]
        if not prefix or prefix != baseline.setdefault(c.drift, prefix) or m.bad_windows:
            raise ValueError("control history or pulse quality check failed")
        name = f"{PERIOD*(1+c.drift):.1f}"
        series.setdefault(name, []).append({
            "charge": c.charge_fc or 0., "voltage": round(m.hold_mv, 4),
            "period": round((m.edges[-1]-m.edges[0])/(GAP-1), 6),
            "errors": [round(e, 6) for e in errors(m.edges, c)],
        })
    print(sum(map(len, baseline.values())), "rows identical across three treatments per input")
    return series


def period(m: Measurement) -> float:
    if len(m.edges) != GAP:
        raise ValueError("need all eight rising edges")
    return (m.edges[-1]-m.edges[0])/(GAP-1)


def read_voltage(label: str, clean: dict[Case, Measurement], runs: dict[Case, Measurement]) -> None:
    """Two clean anchors. Predict the ring's period from the voltage at the last falling edge."""
    fast, slow = (clean[Case(drift=d)] for d in (DRIFTS[0], DRIFTS[-1]))
    slope = (period(slow)-period(fast))/(slow.before_mv-fast.before_mv)
    samples = [(period(m), m.before_mv, PERIOD*(1+c.drift)) for c,m in runs.items() if c.mode == "learn"]
    estimates = [period(fast) + (v-fast.before_mv)*slope for _,v,_ in samples]
    residual = [y-p for y,(p,_,_) in zip(estimates, samples, strict=True)]
    actual = rmse([p-target for p,_,target in samples])
    print(f"{label:20} {len(samples):3}    {rmse(residual):.5f}    {max(map(abs,residual)):.5f}"
          f"     {actual:.5f}    {rmse([p-PERIOD for p,_,_ in samples]):.5f}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    root = parser.parse_args().root
    clean = read(root, "clean")
    print("Period, average voltage during the gap, active and silent power, startup and total energy")
    for c, m in clean.items():
        ticks, _ = clocks(c)
        total = m.energy_pj(ticks)
        print(f"{c.mode:5} {c.drift:+.0%} {period(m):.4f} ns  {m.hold_mv:.3f} mV"
              f"  {m.active:.3f} {m.silent:.3f} µW  {m.startup_pj:.3f} {total:.3f} pJ")
    print("RMS errors in ns             first  eighth   all   spacing")
    noisy = read(root, "noisy")
    trains = [c for c in noisy if c.mode == "learn"]
    fixed = Case(mode="fixed")
    delay = errors(clean[fixed].edges, fixed)[0]
    fixed_errors = [errors(noisy[replace(c, mode="fixed")].edges, c) for c in trains]
    compare("fixed raw", fixed_errors)
    constant = compare("fixed minus latency", [[e-delay for e in row] for row in fixed_errors])
    analog = compare("learn", [errors(noisy[c].edges, c) for c in trains])
    curves = {"fixed": constant, "ring": analog}
    for count in (32, 64, 128, 256, 1024):
        curves[str(count)] = compare(f"{count} output positions", [errors(digital_edges(c, count), c) for c in trains])
    compare("digital 11 bits", [errors(slots(c, .25, 11), c) for c in trains])
    for gain in (.5, .25):
        compare(f"digital 16-bit gain {gain}", [errors(slots(c, gain), c) for c in trains])
    data = {"trials": chart(root), "noisy": curves}
    (root / "speed_runs.js").write_text(f"const holdover = {json.dumps(data)};\n")
    print("Training on 32 other starts at three speeds, 64 observations")
    calibration = [Case(seed, d) for seed in range(32) for d in DRIFTS]
    for bits in (9, 10, 11, 16):
        compare(f"quarter gain {bits} bits", [errors(slots(c, .25, bits), c) for c in calibration])
    fresh = read(root, "fresh")
    for n in (41, 64):
        tests = [c for c in fresh if c.observations == n]
        compare(f"learn after {n} pulses", [errors(fresh[c].edges, c) for c in tests])
        for count in (32, 128, 256):
            compare(f"{count} positions after {n}", [errors(digital_edges(c, count), c) for c in tests])
        for g in (.25, .5):
            compare(f"digital {g} after {n}", [errors(slots(c, g, 11), c) for c in tests])
    for suite in ("corners", "passives", "mismatch"):
        runs = read(root, suite)
        if suite == "corners":
            runs.update({c: clean[c] for c in (Case(drift=d) for d in DRIFTS if d)})
        good = [errors(m.edges, c) for c, m in runs.items() if not m.bad_windows]
        print(f"{suite} passed all 24 pulse checks in {len(good)}/{len(runs)} runs")
        if good:
            compare(f"{suite} passing", good)
    print("Period errors in ns. Last falling-edge voltage predicts the ring (RMS, max), ring vs target, 40 ns vs ring")
    read_voltage("noisy", clean, noisy)
    for n in (41, 64):
        read_voltage(f"fresh after {n}", clean, {c:m for c,m in fresh.items() if c.observations == n})
    read_voltage("mismatch", clean, read(root, "mismatch"))
    base = clean | noisy | read(root, "corners")
    fine = read(root, "fine")
    changes = [abs(a-b) for c, m in fine.items() for a, b in
               zip(m.edges, base[replace(c, fine=False)].edges, strict=True)]
    print(f"Half step in the {len(fine)} fine-suite cases only. {len(changes)} edges moved by "
          f"mean {fmean(changes):.5f}, max {max(changes):.5f} ns")


if __name__ == "__main__":
    main()
