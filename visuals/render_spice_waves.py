"""Plot the four fixed inputs from run_sky130.py --bench xor_9osc."""

import argparse
import math
import sys
from pathlib import Path

from sheet import GRID, HERE, RUST, SOFT, TEAL, ink, label, line, page

sys.path.insert(0, str(HERE.parent / "spice"))
from run_sky130 import xor_trace


def draw(trace: Path, output: Path) -> int:
    rows, scores = xor_trace(trace)
    total = sum(r.passed for r in scores)
    c = page(
        "XOR compares two waves",
        "Each row comes from a separate circuit with one fixed pair of input bits.",
    )
    label(c, 1840, 110, f"{total} / 4 pass", 50, TEAL if total == 4 else RUST, align=1)
    for title, start in (("Bits", 82), ("Goal", 202), ("Similarity", 1362), ("Supply", 1584)):
        label(c, start, 273, title, bold=True)
    for start, text, color, dashes in [(408, "Reference", SOFT, [9, 7]), (721, "Output", TEAL, [])]:
        c.set_dash(dashes)
        line(c, start, 264, start + 63, 264, color, 4)
        c.set_dash([])
        label(c, start + 82, 273, text)
    high = max(1, math.ceil(max(abs(v) for r in rows for v in r[1:9])))
    label(c, 1292, 273, f"±{high} V", color=SOFT, align=1)
    t0, end = rows[0][0], rows[-1][0]
    for j in range(6):
        x = 408 + 884 * j / 5
        line(c, x, 312, x, 927)
        label(c, x, 967, f"{(t0 + j * (end - t0) / 5) * 1e9:.0f}", 24, SOFT, align=0.5)
    for index, case in enumerate(scores):
        y = 380 + index * 159
        line(c, 408, y, 1292, y, GRID, 1)
        label(c, 82, y + 13, case.inputs, 38, bold=True)
        label(c, 202, y + 10, "Same" if case.inputs[0] == case.inputs[1] else "Opposite", 32)
        for k, color in enumerate([TEAL, SOFT]):
            ink(c, color)
            c.set_line_width(5 if k == 0 else 3)
            c.set_dash([] if k == 0 else [9, 7])
            for row in rows:
                c.line_to(
                    408 + 884 * (row[0] - t0) / (end - t0), y - 70 * row[2 + 2 * index - k] / high
                )
            c.stroke()
        c.set_dash([])
        color = TEAL if case.passed else RUST
        label(c, 1362, y - 1, f"{case.similarity:+.3f}", 34, color, bold=True)
        label(c, 1364, y + 40, "Pass" if case.passed else "Fail", 26, color)
        power = "Unrecorded" if case.power is None else f"{case.power:.1f} µW"
        label(c, 1584, y + 10, power, 31)
    label(c, 82, 967, "Time in nanoseconds", 24, SOFT)
    line(c, 80, 993, 1840, 993)
    label(
        c,
        82,
        1043,
        "Both waves must swing and repeat. A match needs +0.85 or higher for same and -0.85 or lower for opposite.",
        26,
    )
    c.get_target().write_to_png(output)
    return total


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trace", type=Path)
    parser.add_argument("output", type=Path, nargs="?", default=HERE / "spice_xor_waveforms.png")
    args = parser.parse_args()
    print(f"{draw(args.trace, args.output)} / 4 pass")
