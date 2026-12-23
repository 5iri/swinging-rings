"""Replay all 411 cues with up to two flipped pixels on one nominal SKY130A decoder."""

import argparse
import math
import random
import sys
import tempfile
from itertools import pairwise
from pathlib import Path

from run_sky130 import SPICE, TECH, simulate

sys.path.insert(0, str(SPICE.parent / "sim"))
from recall import MASK, PIXELS, WORDS, cases


def bench(cues: list[int], library: Path) -> str:
    lines = ["Fixed 4x4 recall, TT, 27 C", f'.lib "{library}" tt', ".temp 27",
             ".option scale=1u", '.include "digital_recall.spice"', "Vdd vp 0 1.8"]
    for i, pixel in enumerate(PIXELS):
        points = ["0 0"]
        last = 0
        for j, word in enumerate(cues, 1):
            bit = word >> (15 - pixel) & 1
            if bit != last:
                points.append(f"{j*10}n {last*1.8} {j*10}.2n {bit*1.8}")
                last = bit
        lines.extend([f"Vin{i} in{i} 0 PWL({' '.join(points)})",
                      f"Xa{i} in{i} n{i} vp 0 phase_inv", f"Xb{i} n{i} b{i} vp 0 phase_inv"])
    lines.extend([
        "Xd b0 b1 b2 b3 b4 b5 b6 b7 v h q vp 0 decode",
        "Cv v 0 16f", "Ch h 0 16f", "Cq q 0 16f",
        f".tran 0.05n {(len(cues)+1)*10}n", ".control", "run",
        "set wr_singlescale", "wrdata wave.txt i(Vdd) v(v) v(h) v(q)", "quit", ".endc", ".end", ""
    ])
    return "\n".join(lines)


def pin_table() -> list[tuple[int, int]]:
    """Expected winners from the three five-pixel votes, including V/H tie breaks."""
    table = []
    for cue in range(1 << 16):
        if cue & MASK != cue:
            continue
        a, b, c, d, e, f, g, h = [(cue >> (15 - i)) & 1 for i in PIXELS]
        vertical, horizontal, checks = a+b+c, d+e+f, g+h
        winner = 0 if vertical > d+e else 1
        if max(vertical, horizontal) <= checks:
            winner = 2
        table.append((WORDS[winner], cue))
    return table


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--all-pins", action="store_true", help="check all 256 pin patterns in ascending order")
    args = parser.parse_args()
    library = (TECH / "ngspice/sky130.lib.spice").resolve(strict=True)
    if args.all_pins:
        pairs = pin_table()
    else:
        pairs = [pair for n in range(3) for pair in cases(n)]
        random.Random(13).shuffle(pairs)
    print(f"{len(pairs)} slots, {len({cue & MASK for _, cue in pairs})} distinct input patterns")
    args.out.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(dir=args.out, prefix="digital-"))
    print(folder, flush=True)
    deck = bench([cue for _, cue in pairs], library)
    rows = simulate(folder, deck, "phase_io.spice", "digital_recall.spice")
    return check(pairs, rows)


def check(pairs: list[tuple[int, int]], rows: list[tuple[float, ...]]) -> int:
    if not pairs or not rows or any(len(r) != 5 or not all(map(math.isfinite, r)) for r in rows):
        raise ValueError("invalid transient")
    if rows[0][0] != 0 or abs(rows[-1][0] - (len(pairs) + 1) * 1e-8) > 1e-14:
        raise ValueError("incomplete transient")
    checks = [0] * len(pairs)
    passed = [True] * len(pairs)
    energy = 0.0
    for a, b in pairwise(rows):
        t = b[0] * 1e9
        if not 0 < b[0] - a[0] < 0.11e-9:
            raise ValueError("non-monotone or incomplete transient")
        if t > 10:
            energy -= 1.8e12 * (a[1] + b[1]) / 2 * (b[0] - max(a[0], 10e-9))
        j = int(t // 10) - 1
        if 0 <= j < len(pairs) and t % 10 >= 8:
            checks[j] += 1
            target, _ = pairs[j]
            passed[j] &= all(v >= 1.62 if word == target else v <= 0.18
                             for word, v in zip(WORDS, b[2:], strict=True))
    if min(checks) < 15 or not math.isfinite(energy) or energy <= 0:
        raise ValueError("missing samples or invalid supply energy")
    print(f"{sum(passed)}/{len(pairs)} correct at 8-10 ns, {energy/len(pairs):.4f} pJ/input on VDD")
    return int(not all(passed))


if __name__ == "__main__":
    raise SystemExit(main())
