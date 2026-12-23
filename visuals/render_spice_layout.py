"""Draw three sets of SKY130 layers at the same scale, from the stored polygons."""

import argparse
from pathlib import Path

import klayout.db as db
from sheet import HERE, INK, RUST, SOFT, TEAL, Canvas, ink, label, line, page

CELL = HERE.parent / "layout" / "diff_delay_cell"
BLUE = "38659a"


def paint(c: Canvas, region: db.Region, color: str, alpha: float = 1) -> None:
    ink(c, color, alpha)
    for poly in region.each():
        if poly.holes():
            raise ValueError("Unexpected hole in an unmerged mask")
        c.new_sub_path()
        for p in poly.each_point_hull():
            c.line_to(p.x, p.y)
        c.close_path()
    c.fill()


def draw(cell: Path, output: Path) -> None:
    layout = db.Layout()
    layout.read(str(cell.with_suffix(".gds")))
    top = layout.top_cell()
    box = top.dbbox()

    def layer(number: int, purpose: int = 20) -> db.Region:
        shapes = db.Region(top.begin_shapes_rec(layout.layer(number, purpose)))
        if shapes.is_empty():
            raise ValueError(f"Missing GDS layer {number}/{purpose}")
        return shapes

    silicon, gates = layer(65), layer(66)
    channels = (silicon & gates).merged()
    devices = cell.with_name(cell.name + "_lvs.spice").read_text().splitlines()
    count = sum("sky130_fd_pr__" in row and row.startswith("X") for row in devices)
    if count != channels.count():
        raise ValueError("Gate crossings disagree with the extracted circuit")

    c = page(
        "Inside one delay stage",
        f"Four stages make a ring. These are three views of the same {box.width():g} by {box.height():g} µm cell.",
    )
    panels = [
        (
            "Transistors",
            "Gate strips cross active silicon.",
            [(silicon, TEAL, 0.54), (gates, RUST, 0.70), (channels, INK, 1)],
        ),
        (
            "Local connections",
            "Contacts reach the first wires.",
            [(layer(67), TEAL, 0.60), (layer(66, 44), INK, 1)],
        ),
        (
            "Metal wires",
            "Squares connect the two levels.",
            [(layer(68), BLUE, 0.74), (layer(69), RUST, 0.68), (layer(68, 44), INK, 1)],
        ),
    ]
    scale = min(480 / box.width(), 530 / box.height())
    for x, (title, explanation, masks) in zip((360, 960, 1560), panels, strict=True):
        label(c, x, 290, title, 36, bold=True, align=0.5)
        c.save()
        c.translate(x, 600)
        unit = scale * layout.dbu
        c.scale(unit, -unit)
        center = top.bbox().center()
        c.translate(-center.x, -center.y)
        for region, color, alpha in masks:
            paint(c, region, color, alpha)
        c.restore()
        label(c, x, 938, explanation, 28, SOFT, align=0.5)
    line(c, 80, 978, 1840, 978)
    label(
        c,
        80,
        1040,
        f"{count} dark crossings on the left match {count} transistor fingers, including dummies.",
        29,
    )
    line(c, 1570, 1030, 1570 + 4 * scale, 1030, INK, 6)
    label(c, 1840, 1040, "4 µm", 29, align=1)
    c.get_target().write_to_png(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, nargs="?", default=HERE / "spice_transistor_layout.png")
    draw(CELL, parser.parse_args().output)
