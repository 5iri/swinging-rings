"""Load every data ring with a phase receiver and record sixteen simultaneous DFF outputs."""

import bisect
import itertools
import math
import shutil
import sys
from collections.abc import Sequence
from typing import TypedDict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "sim"))
from recall import N, Edge, cut, orient  # noqa: E402


class Samples(TypedDict):
    clock_window_covered: bool
    sample_scores: list[int | None]
    sample_words: list[str | None]
    samples: int
    stable: bool


def attach(folder: Path, buffered: bool = False) -> str:
    shutil.copy(Path(__file__).with_name("phase_io.spice"), folder)
    clock = "clk_raw" if buffered else "data_clk"
    lines = ['.include "phase_io.spice"', f"Xclock qp0 qn0 {clock} vdd 0 phase_sense"]
    if buffered:
        lines.extend(["Xclk_b1 clk_raw clk_mid vdd 0 phase_inv",
                      "Xclk_b2 clk_mid data_clk vdd 0 phase_inv", "Cclk data_clk 0 4f"])
    for i in range(N):
        lines.extend(
            [
                f"Xdff{i} p{i} n{i} data_clk bit{i} vdd 0 phase_readout",
                f"Cbit{i} bit{i} 0 4f",
            ]
        )
    with (folder / "array.spice").open("a") as f:
        f.write("\n".join(lines) + "\n")
    return " v(data_clk) " + " ".join(f"v(bit{i})" for i in range(N))


def evaluate(rows: Sequence[Sequence[float]], cue: Sequence[int], edges: Sequence[Edge],
             target: str | None, ring_mhz: float | None) -> Samples:
    # Fixed post-edge delay allows DFF propagation. The sampled logic rails carry
    # the result; the target is used only for scoring after cue-based orientation.
    times = [r[0] for r in rows]
    column = 3 + N
    clock_edges = []
    scores: list[int | None] = []
    words: list[str | None] = []
    for earlier, later in itertools.pairwise(rows):
        if not (earlier[column] < 0.9 <= later[column] and earlier[0] >= 1.4e-6):
            continue
        edge = earlier[0] + (0.9 - earlier[column]) * (later[0] - earlier[0]) / (
            later[column] - earlier[column]
        )
        j = bisect.bisect_left(times, edge + 2e-9)
        if j == len(rows):
            continue
        clock_edges.append(edge)
        values = rows[j][column + 1 :]
        if len(values) != N or any(
            not math.isfinite(v) or 0.18 < v < 1.62 for v in values
        ):
            scores.append(None)
            words.append(None)
            continue
        bits = [int(v >= 1.62) for v in values]
        # Normalize to ring 0. Its physical sample can be high or low.
        bits = [b ^ bits[0] for b in bits]
        bits = orient(bits, cue)
        scores.append(
            sum(x == int(y) for x, y in zip(bits, target, strict=True))
            if target
            else cut(bits, edges)
        )
        words.append("".join(map(str, bits)))
    period = 1e-6 / ring_mhz if ring_mhz and ring_mhz > 0 else None
    covered = bool(
        period
        and len(clock_edges) >= 3
        and clock_edges[0] - 1.4e-6 <= 1.5 * period
        and rows[-1][0] - clock_edges[-1] <= 1.5 * period + 2e-9
        and all(
            0.5 * period < b - a < 1.5 * period
            for a, b in itertools.pairwise(clock_edges)
        )
    )
    return {
        "clock_window_covered": covered,
        "sample_scores": scores,
        "sample_words": words,
        "samples": len(scores),
        "stable": bool(covered and words[0] is not None and len(set(words)) == 1),
    }


def accepted(sampled: Samples, optimum: int) -> bool:
    scores = sampled["sample_scores"]
    return bool(sampled["stable"] and scores and all(v == optimum for v in scores))
