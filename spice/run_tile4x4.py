"""Generate, simulate and score a 16-node SKY130A King's graph at 1.8 V."""

import argparse
import csv
import json
import math
import random
import re
import shutil
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from run_sky130 import INIT, PDK, execute, waveform
from run_sky130 import SPICE as SPICE
from run_sky130 import Row as Row
from run_sky130 import Rows as Rows
from run_sky130 import average as average
from run_sky130 import rising_edges as rising_edges
from run_sky130 import window as window

sys.path.insert(0, str(SPICE.parent / "sim"))
import tile_clocked as tile_clocked
from recall import PICTURES as PICTURES
from recall import Edge, cut, orient, weights
from recall import N as N
from recall import graph as graph

Arguments = argparse.Namespace | SimpleNamespace
Metrics = dict[str, Any]  # Heterogeneous JSON and CSV fields at the reporting boundary.

PATTERNS = PICTURES[:2]  # Historical two-picture runs


def workload(args: Arguments, edges: list[Edge]) -> tuple[list[int], list[int], int]:
    rng = random.Random(args.cue_seed)
    patterns = getattr(args, "templates", PATTERNS)
    if args.task == "cut":
        # Undirected cut and its complement have the same score. Fix bit zero.
        optimum = max(
            cut([(mask >> i) & 1 for i in range(N)], edges)
            for mask in range(0, 1 << N, 2)
        )
        return [rng.randrange(2) for _ in range(N)], [-1] * len(edges), optimum
    cue = list(map(int, patterns[args.pattern]))
    for i in rng.sample(range(N), getattr(args, "flips", 4)):
        cue[i] ^= 1
    return cue, weights(patterns, edges, getattr(args, "positive_only", False)), N


def generate(folder: Path, args: Arguments, cue: list[int], weights: list[int], edges: list[Edge], library: Path) -> None:
    section = "tt_mm" if args.seed else "tt"
    (folder / "models.spice").write_text(
        f'.lib "{library}" {section}\n.option scale=1u seed={args.seed or 1} seedinfo\n'
        f".param buf_input_scale=0.55 offset={args.offset} amplitude={args.amplitude} vk_on={args.vk} ref_bias={args.ref_bias}\n.temp {args.temp}\n"
    )
    lines = []
    for i, bit in enumerate(cue):
        rails = "refn refp" if bit else "refp refn"
        lines.append(
            f"Xo{i} p{i} n{i} qp{i} qn{i} va 0 rst rstb {rails} vdd 0 diff_ring_osc4"
        )
    cells = {1: "plus", -1: "minus", 0: "off"}
    for (i, j), w in zip(edges, weights, strict=True):
        pins = f"Xe{i}_{j} p{i} n{i} p{j} n{j} vk vdd"
        if args.hardwired:
            lines.append(f"{pins} 0 coupler_{cells[w]}")
        else:
            lines.append(f"{pins} tile_edge code={w}")
    (folder / "array.spice").write_text("\n".join(lines) + "\n")
    shutil.copyfile(SPICE / "cells.spice", folder / "cells.spice")
    signals = " ".join(f"v(p{i},n{i})" for i in range(N))
    if getattr(args, "clocked", False):
        signals += tile_clocked.attach(folder)
    template = (SPICE / "tb_tile4x4.spice").read_text()
    (folder / "bench.spice").write_text(
        template.replace("@WAVEFORM@", f"wrdata wave.txt i(Vdd) v(refp,refn) {signals}")
    )
    (folder / ".spiceinit").write_text(INIT)


def crossing_frequency(rows: Rows, col: int) -> float | None:
    crossings = rising_edges(rows, col)
    if len(crossings) < 2:
        return None
    return (len(crossings) - 1) * 1e-6 / (crossings[-1] - crossings[0])


def _fft(buf: list[complex]) -> list[complex]:
    n = len(buf)
    j = 0
    for i in range(1, n):
        bit = n >> 1
        while j & bit:
            j ^= bit
            bit >>= 1
        j ^= bit
        if i < j:
            buf[i], buf[j] = buf[j], buf[i]
    size = 2
    while size <= n:
        half = size // 2
        step = -2.0 * math.pi / size
        w_step = complex(math.cos(step), math.sin(step))
        for start in range(0, n, size):
            w = 1.0 + 0.0j
            for k in range(half):
                u = buf[start + k]
                v = buf[start + k + half] * w
                buf[start + k] = u + v
                buf[start + k + half] = u - v
                w *= w_step
        size <<= 1
    return buf


def frequency(rows: Rows, col: int) -> float | None:
    """Estimate fundamental oscillation frequency (MHz) via zero-padded Hann FFT.

    Unlike raw zero-crossing counting (see crossing_frequency), this avoids
    3x/5x over-counting on harmonically distorted waveforms with multiple
    crossings per fundamental period.
    """
    if len(rows) < 4:
        return None
    t0, t1 = rows[0][0], rows[-1][0]
    span = t1 - t0
    if span <= 0:
        return None
    n_samp = 512
    dt = span / (n_samp - 1)
    times = [r[0] for r in rows]
    vals = []
    idx = 0
    last = len(rows) - 2
    for k in range(n_samp):
        tk = t0 + k * dt
        while idx < last and times[idx + 1] < tk:
            idx += 1
        a, b = rows[idx], rows[idx + 1]
        frac = (tk - a[0]) / (b[0] - a[0]) if b[0] > a[0] else 0.0
        vals.append(a[col] + frac * (b[col] - a[col]))
    mean = sum(vals) / n_samp
    centered = [v - mean for v in vals]
    if sum(v * v for v in centered) / n_samp < 1e-8:
        return None
    n_fft = 4096
    buf = [0j] * n_fft
    for k, v in enumerate(centered):
        w = 0.5 * (1.0 - math.cos(2.0 * math.pi * k / (n_samp - 1)))
        buf[k] = complex(v * w, 0.0)
    spec = _fft(buf)
    # Ignore DC leakage below 2 cycles per window.
    k_min = max(1, math.ceil(2.0 * n_fft / (n_samp - 1)))
    k_max = n_fft // 2 - 1
    mags = [abs(spec[k]) for k in range(k_max + 1)]
    peak_k = max(range(k_min, k_max), key=lambda k: mags[k])
    peak_mag = mags[peak_k]
    if peak_mag <= 0:
        return None
    # If the dominant bin is a 2nd/3rd harmonic of a strong fundamental, choose
    # the lowest local peak carrying >= 45% of the global peak amplitude.
    chosen_k = peak_k
    for div in (3, 2):
        sub = peak_k // div
        lo, hi = max(k_min, sub - 4), min(k_max - 1, sub + 4)
        if lo < hi:
            cand = max(range(lo, hi + 1), key=lambda k: mags[k])
            if (
                mags[cand] >= 0.45 * peak_mag
                and mags[cand] >= mags[cand - 1]
                and mags[cand] >= mags[cand + 1]
            ):
                chosen_k = cand
                break
    # Parabolic log-magnitude interpolation for sub-bin accuracy.
    y0, y1, y2 = (
        math.log(max(mags[chosen_k - 1], 1e-30)),
        math.log(max(mags[chosen_k], 1e-30)),
        math.log(max(mags[chosen_k + 1], 1e-30)),
    )
    denom = y0 - 2.0 * y1 + y2
    delta = 0.5 * (y0 - y2) / denom if abs(denom) > 1e-12 else 0.0
    delta = max(-0.5, min(0.5, delta))
    return (chosen_k + delta) / (n_fft * dt) * 1e-6


def variance(rows: Rows, col: int) -> float:
    mean = average(rows, lambda r: r[col])
    return average(rows, lambda r: (r[col] - mean) ** 2)


def alignment(rows: Rows, i: int, ref_col: int = 2) -> float:
    col = 3 + i
    mx = average(rows, lambda r: r[col])
    mr = average(rows, lambda r: r[ref_col])
    xx = average(rows, lambda r: (r[col] - mx) ** 2)
    rr = average(rows, lambda r: (r[ref_col] - mr) ** 2)
    rx = average(rows, lambda r: (r[col] - mx) * (r[ref_col] - mr))
    return rx / math.sqrt(rr * xx) if rr * xx else 0.0


def score(folder: Path, args: Arguments, rows: Rows, cue: list[int], weights: list[int],
          edges: list[Edge], optimum: int) -> Metrics:
    write = window(rows, 90e-9, 200e-9)
    before = window(rows, 1e-6, 1.4e-6)
    final = window(rows, 1.4e-6, 1.8e-6)
    active = window(rows, 200e-9, 1.8e-6)
    ref = frequency(final, 2)
    pre_shil = window(rows, 210e-9, 500e-9)
    nodes: list[Metrics] = []
    reference_swing = variance(final, 2)
    relative_bits = []
    pair_swing_ok = min(variance(before, 3), variance(final, 3)) >= 0.1
    ref_swing_ok = min(variance(before, 2), reference_swing) >= 0.1
    base_freq = frequency(final, 3)
    for i in range(N):
        rho, prior = alignment(final, i), alignment(before, i)
        f = frequency(final, i + 3)
        ms = variance(final, i + 3)
        swing_ok = min(ms, variance(before, i + 3)) >= 0.1
        write_rho = alignment(write, i)
        bit = int(rho < 0)
        # Ring 0 also provides an internal readout for the spin-inversion-symmetric tasks.
        pair_rho = alignment(final, i, ref_col=3)
        pair_prior = alignment(before, i, ref_col=3)
        relative_bits.append(int(pair_rho < 0))
        pair_stable = bool(
            pair_swing_ok
            and base_freq
            and f
            and abs(f / base_freq - 1) <= 0.03
            and swing_ok
            and abs(pair_rho) >= 0.85
            and abs(pair_prior) >= 0.85
            and pair_rho * pair_prior > 0
        )
        stable = bool(
            ref_swing_ok
            and ref
            and f
            and abs(f / ref - 1) <= 0.03
            and swing_ok
            and abs(rho) >= 0.85
            and abs(prior) >= 0.85
            and prior * rho > 0
        )
        nodes.append(
            {
                "node": i,
                "degree": sum(i in e for e in edges),
                "cue": cue[i],
                "active_degree": sum(i in e and w != 0 for e, w in zip(edges, weights, strict=True)),
                "pre_shil_MHz": frequency(pre_shil, i + 3),
                "written": int(write_rho < 0),
                "write_correlation": write_rho,
                "write_swing_V2": variance(write, i + 3),
                "bit": bit,
                "frequency_MHz": f,
                "crossing_MHz": crossing_frequency(final, i + 3),
                "ring0_correlation": pair_rho,
                "ring0_locked": pair_stable,
                "swing_ms_V2": ms,
                "previous_correlation": prior,
                "correlation": rho,
                "locked": stable,
            }
        )
    with (folder / "nodes.csv").open("w") as fp:
        writer = csv.DictWriter(fp, fieldnames=nodes[0].keys())
        writer.writeheader()
        writer.writerows(nodes)
    bits = [n["bit"] for n in nodes]

    templates = getattr(args, "templates", PATTERNS)

    def value(b: list[int]) -> int:
        if args.task == "cut":
            return cut(b, edges)
        return sum(x == int(y) for x, y in zip(b, templates[args.pattern], strict=True))

    # Choose global orientation from the loaded cue only; the decoder cannot see the target.
    relative_bits = orient(relative_bits, cue)
    # Two-pattern clipped Hebbian weights vanish across the template-agreement boundary.
    # Report both islands in the same decoded orientation; never orient them independently.
    island_matches: list[int | None] = [None, None]
    if args.task == "recall" and len(templates) == 2:
        target = templates[args.pattern]
        for group in (0, 1):
            island_matches[group] = sum(
                relative_bits[i] == int(target[i])
                for i in range(N)
                if int(templates[0][i] == templates[1][i]) == group
            )
    write_ok = variance(write, 2) >= 0.1 and all(
        n["cue"] == n["written"]
        and abs(n["write_correlation"]) >= 0.85
        and n["write_swing_V2"] >= 0.1
        for n in nodes
    )
    power = average(active, lambda r: -1.8 * r[1]) * 1e6
    init_energy = (
        average(window(rows, rows[0][0], 200e-9), lambda r: -1.8 * r[1])
        * (200e-9 - rows[0][0])
        * 1e12
    )
    freqs = [n["frequency_MHz"] for n in nodes if n["frequency_MHz"] is not None]
    return {
        "task": args.task,
        "templates": templates if args.task == "recall" else None,
        "flips": getattr(args, "flips", 4) if args.task == "recall" else None,
        "pattern": args.pattern if args.task == "recall" else None,
        "seed": args.seed,
        "cue_seed": args.cue_seed,
        "cue": "".join(map(str, cue)),
        "positive_only": getattr(args, "positive_only", False),
        "temp_C": args.temp,
        "offset_V": args.offset,
        "vk_V": args.vk,
        "ref_bias_V": args.ref_bias,
        "amplitude": args.amplitude,
        "hardwired": args.hardwired,
        "shortcut": args.shortcut,
        "active_edges": sum(w != 0 for w in weights),
        "edges": len(edges),
        "write_ok": write_ok,
        "relative_accepted": write_ok
        and value(relative_bits) == optimum
        and all(n["ring0_locked"] for n in nodes),
        "reference_accepted": write_ok
        and value(bits) == optimum
        and all(n["locked"] for n in nodes),
        "relative_bits": "".join(map(str, relative_bits)),
        "ref_swing_V2": reference_swing,
        "relative_score": value(relative_bits),
        "template_disagree_matches": island_matches[0],
        "template_agree_matches": island_matches[1],
        "reference_best_global_matches": max(value(bits), N - value(bits))
        if args.task == "recall"
        else None,
        "ring0_locked": sum(n["ring0_locked"] for n in nodes),
        "cue_correct": sum(n["written"] == n["cue"] for n in nodes),
        "initial_score": value(cue),
        "score": value(bits),
        "optimum": optimum,
        "locked": sum(n["locked"] for n in nodes),
        "pre_shil_ref_MHz": frequency(pre_shil, 2),
        "ref_MHz": ref,
        "min_MHz": min(freqs, default=None),
        "crossing_max_MHz": max((n["crossing_MHz"] for n in nodes if n["crossing_MHz"] is not None), default=None),
        "max_MHz": max(freqs, default=None),
        "swing_min_V2": min(n["swing_ms_V2"] for n in nodes),
        "swing_max_V2": max(n["swing_ms_V2"] for n in nodes),
        "mean_power_uW": power,
        "attempt_pJ": power * 1.6,
        "init_pJ": init_energy,
        "full_pJ": init_energy + power * 1.6,
        "bits": "".join(map(str, bits)),
    }


def run(argv: list[str] | None = None) -> tuple[Path, Metrics]:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--readout",
        choices=["reference", "relative"],
        default="relative",
        help="score against master phase, or ring 0 with cue-majority orientation",
    )
    p.add_argument(
        "--clocked",
        action="store_true",
        help="sample 16 physical DFFs using ring 0 quadrature; also require sampled solution",
    )
    p.add_argument("--task", choices=["cut", "recall"], required=True)
    p.add_argument("--pattern", type=int, default=0)
    p.add_argument(
        "--templates",
        nargs="+",
        default=PATTERNS,
        help="binary recall templates in row-major order",
    )
    p.add_argument("--flips", type=int, choices=range(N + 1), default=4)
    p.add_argument("--cue-seed", type=int, default=13)
    p.add_argument(
        "--seed",
        type=int,
        default=0,
        help="0 selects nominal TT; positive seeds select tt_mm",
    )
    p.add_argument("--temp", type=float, default=27)
    p.add_argument("--offset", type=float, default=0)
    p.add_argument(
        "--ref-bias",
        type=float,
        default=0.72,
        help="master reference ring tail bias, V",
    )
    p.add_argument(
        "--vk", type=float, default=0.72, help="coupler tail-gate voltage after reset"
    )
    p.add_argument("--amplitude", type=float, default=0.11)
    p.add_argument(
        "--hardwired",
        action="store_true",
        help="instantiate only one bank per location for a loading comparison",
    )
    p.add_argument(
        "--shortcut", action="store_true", help="add one diagonal corner-to-corner edge"
    )
    p.add_argument(
        "--pdk-root", type=Path, default=PDK
    )
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--positive-only", action="store_true", help="disable negative recall couplers")
    args = p.parse_args(argv)
    if args.positive_only and args.task != "recall":
        p.error("--positive-only requires --task recall")
    if any(
        not re.fullmatch(r"[01]{16}", t) for t in args.templates
    ) or not 0 <= args.pattern < len(args.templates):
        p.error("templates must be 16 bits and the pattern index must select one")
    if args.seed < 0:
        p.error("mismatch seed must be nonnegative")
    library = (
        args.pdk_root.expanduser() / "sky130A/libs.tech/ngspice/sky130.lib.spice"
    ).resolve(strict=True)
    for param in (args.temp, args.offset, args.vk, args.ref_bias, args.amplitude):
        if not math.isfinite(param):
            p.error("sweep parameters must be finite")
    edges = graph(args.shortcut)
    cue, weights, optimum = workload(args, edges)
    args.out.mkdir(parents=True, exist_ok=True)
    folder = Path(
        tempfile.mkdtemp(
            dir=args.out, prefix=f"{args.task}-{args.temp:g}C-{args.seed}-"
        )
    ).resolve()
    generate(folder, args, cue, weights, edges, library)
    try:
        log = execute(folder)
    except RuntimeError as exc:
        raise SystemExit(f"simulator error: {folder}") from exc
    rows = waveform(folder, log)
    result = score(folder, args, rows, cue, weights, edges, optimum)
    result["readout"] = args.readout
    result["accepted"] = result[f"{args.readout}_accepted"]
    if args.clocked:
        sampled = tile_clocked.evaluate(
            rows,
            cue,
            edges,
            args.templates[args.pattern] if args.task == "recall" else None,
            frequency(window(rows, 1.4e-6, 1.8e-6), 3),
        )
        result["clocked"] = sampled
        result["accepted"] &= tile_clocked.accepted(sampled, optimum)
    (folder / "result.json").write_text(
        json.dumps(result, indent=2, allow_nan=False) + "\n"
    )
    return folder, result


def main() -> int:
    folder, result = run()
    print(folder, json.dumps(result), flush=True)
    return 0 if result["accepted"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
