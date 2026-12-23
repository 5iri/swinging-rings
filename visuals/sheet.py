"""Shared drawing scale for the circuit figures and the moving rings."""

from pathlib import Path
from typing import TypeAlias

import cairo

Canvas: TypeAlias = "cairo.Context[cairo.ImageSurface]"
HERE = Path(__file__).resolve().parent
INK = "15322f"
SOFT = "47635e"
TEAL = "006e60"
RUST = "b34113"
GRID = "c8d5d0"
PAPER = "fcfbf6"


def ink(c: Canvas, color: str, opacity: float = 1) -> None:
    r, g, b = bytes.fromhex(color)
    c.set_source_rgba(r / 255, g / 255, b / 255, opacity)


def label(
    c: Canvas,
    x: float,
    y: float,
    text: str,
    size: float = 26,
    color: str = INK,
    *,
    bold: bool = False,
    serif: bool = False,
    align: float = 0,
) -> None:
    c.select_font_face(
        "DejaVu Serif" if serif else "DejaVu Sans",
        cairo.FONT_SLANT_NORMAL,
        cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL,
    )
    c.set_font_size(size)
    box = c.text_extents(text)
    start = x - box.x_advance * align
    if (
        start < 0
        or start + box.x_advance > 1920
        or y + box.y_bearing < 0
        or y + box.y_bearing + box.height > 1080
    ):
        raise ValueError(f"Off page at {x}, {y} with {text!r}")
    c.move_to(start, y)
    ink(c, color)
    c.show_text(text)
    c.new_path()


def line(
    c: Canvas, x: float, y: float, end_x: float, end_y: float, color: str = GRID, width: float = 2
) -> None:
    ink(c, color)
    c.set_line_width(width)
    c.move_to(x, y)
    c.line_to(end_x, end_y)
    c.stroke()


def page(title: str, subtitle: str) -> Canvas:
    c = cairo.Context(cairo.ImageSurface(cairo.FORMAT_RGB24, 1920, 1080))
    ink(c, PAPER)
    c.paint()
    label(c, 80, 108, title, 64, serif=True)
    label(c, 82, 168, subtitle, 32, SOFT)
    line(c, 80, 211, 1840, 211)
    return c
