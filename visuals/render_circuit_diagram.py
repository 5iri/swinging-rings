"""Draw the coupling signs in one standalone XOR circuit, omitting bias and reset lines."""

import argparse
import math
from pathlib import Path

from sheet import (
    GRID,
    HERE,
    INK,
    PAPER,
    RUST,
    SOFT,
    TEAL,
    Canvas,
    ink,
    label,
    line,
    page,
)

DECK = HERE.parent / "spice" / "tb_xor_9osc.spice"


def couplings(path: Path) -> dict[tuple[int, int], str]:
    """Read pairs from the nets. Reject wiring the drawing cannot show."""
    pins = {(f"o{i}_ip", f"o{i}_in"): i for i in range(8)}
    pins["out_p", "out_n"] = 8
    edges: dict[tuple[int, int], str] = {}
    for record in path.read_text().splitlines():
        if not record.startswith("Xc_"):
            continue
        name, a, b, x, y, *_, kind = record.split()
        i, j = pins[a, b], pins[x, y]
        if name != f"Xc_{i}_{j}" or (i, j) in edges or kind.endswith("_1way") != (j != 8):
            raise ValueError(f"Check connection {record}")
        sign = kind.removeprefix("coupler_").removesuffix("_1way")
        edges[i, j] = {"plus": "+", "minus": "\u2212", "off": "off"}[sign]
    if len(edges) != 21 or edges[0, 8] != "off":
        raise ValueError("Check the direct reference path and the number of links")
    return edges


def marker(c: Canvas, x: int, y: int, text: str, radius: int = 33) -> None:
    color = {"+": TEAL, "\u2212": RUST}.get(text, INK)
    ink(c, PAPER)
    c.arc(x, y, radius, 0, math.tau)
    c.fill_preserve()
    ink(c, color)
    c.set_line_width(4)
    c.stroke()
    size = 42 if radius == 33 else 34
    label(c, x, y + 12, text, size, color, bold=True, align=0.5)


def draw(deck: Path, output: Path) -> None:
    edges = couplings(deck)
    c = page(
        "How seven rings compute XOR",
        "A and B copy the reference wave. A 1 flips the copy. Five middle rings each feel all three waves.",
    )
    for x, title in zip(
        (190, 414, 638, 960, 1310, 1680),
        ("Reference", "A", "B", "Ring", "Feedback", "Output"),
        strict=True,
    ):
        label(c, x, 289, title, 33, bold=True, align=0.5)
    for x in (190, 414, 638):
        line(c, x, 314, x, 888, GRID, 4)
    for j in range(3, 8):
        y = 366 + (j - 3) * 129
        line(c, 190, y, 797, y, GRID, 4)
        for i, x in enumerate((190, 414, 638)):
            marker(c, x, y, edges[i, j])
        label(c, 836, y + 17, "→", 54, SOFT, align=0.5)
        marker(c, 960, y, f"R{j}", 50)
        sign = edges[j, 8]
        if sign == "off":
            label(c, 1310, y + 10, "Off", 30, SOFT, align=0.5)
            continue
        line(c, 1060, y, 1470, y, SOFT, 3)
        for direction in (-1, 1):
            line(c, 1060, y, 1075, y + direction * 12, SOFT, 3)
        marker(c, 1310, y, sign)
        line(c, 1470, y, 1470, 624, SOFT, 3)
    line(c, 1470, 624, 1540, 624, SOFT, 3)
    for direction in (-1, 1):
        line(c, 1540, 624, 1525, 624 + direction * 12, SOFT, 3)
    marker(c, 1680, 624, "R8", 75)
    label(c, 1680, 785, "Compare R8 with", 28, align=0.5)
    label(c, 1680, 825, "the reference.", 28, align=0.5)
    line(c, 80, 970, 1840, 970)
    label(c, 80, 1034, "+  Favors moving together", 28, TEAL, bold=True)
    label(c, 610, 1034, "\u2212  Favors half a turn apart", 28, RUST, bold=True)
    label(c, 1840, 1034, "The direct reference link to R8 is off.", 28, SOFT, align=1)
    c.get_target().write_to_png(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, nargs="?", default=HERE)
    draw(DECK, parser.parse_args().folder / "xor_circuit_schematic.png")
