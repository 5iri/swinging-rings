"""Place SKY130 cells and check the planned wiring for the two 2 × 2 tiles.

Coordinates are in micrometres. Bounding boxes give a quick preflight.
Only checking the extracted layout can establish electrical equivalence.
"""

from collections.abc import Sequence
from pathlib import Path
from typing import NamedTuple

import klayout.db as db

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / ".local" / "layout"
Rect = tuple[float, float, float, float]
Pad = tuple[str, Rect]
Pin = tuple[str, str]
SPACING = {"metal1": 0.20, "metal2": 0.20, "metal3": 0.35, "metal4": 0.35, "metal5": 1.80}
VIA_BOX = {"via1": 0.28, "via2": 0.30, "via3": 0.34, "via4": 1.18}
VIA_LAYERS = {f"via{i}": (f"metal{i}", f"metal{i + 1}") for i in range(1, 5)}
GDS = {
    **{f"metal{i}": (67 + i, 20) for i in range(1, 6)},
    **{f"via{i}": (67 + i, 44) for i in range(1, 5)},
    "capm": (89, 44),
}


def gap(a: Rect, b: Rect) -> float:
    """Negative where boxes overlap, zero where they touch."""
    return max(a[0] - b[2], b[0] - a[2], a[1] - b[3], b[1] - a[3])


def connected_to(start: Rect, remaining: list[Rect], tolerance: float = 0) -> list[Rect]:
    """Take the touching component out of remaining, following chains of pads."""
    connected = [start]
    for here in connected:
        for other in remaining[:]:
            if gap(here, other) <= tolerance:
                connected.append(other)
                remaining.remove(other)
    return connected[1:]


def box(r: Rect, margin: float = 0) -> db.Box:
    x0, y0, x1, y1 = r
    return db.Box(
        round((x0 - margin) * 1000),
        round((y0 - margin) * 1000),
        round((x1 + margin) * 1000),
        round((y1 + margin) * 1000),
    )


def rect(b: db.Box) -> Rect:
    return b.left * 0.001, b.bottom * 0.001, b.right * 0.001, b.top * 0.001


def cut(via: str, x: float, y: float) -> Rect:
    half = VIA_BOX[via] / 2
    return x - half, y - half, x + half, y + half


class Macro:
    def __init__(self, name: str, pins: dict[str, Pad]) -> None:
        self.name = name
        self.pins = pins
        ly = db.Layout()
        ly.read(str(HERE / f"{name}.gds"))
        if ly.dbu != 0.001:
            raise ValueError(f"{name} must use a 1 nm grid")
        top = ly.top_cell()
        self.bbox = rect(top.bbox())
        self.shapes: dict[str, list[Rect]] = {}
        for layer, (number, purpose) in GDS.items():
            region = db.Region(top.begin_shapes_rec(ly.layer(number, purpose)))
            self.shapes[layer] = [rect(p.bbox()) for p in region.each_merged()]


class Instance(NamedTuple):
    macro: Macro
    x: float
    y: float

    def translate(self, r: Rect) -> Rect:
        # Magic places the lower-left corner of the bounding box at (x, y).
        dx, dy = self.x - self.macro.bbox[0], self.y - self.macro.bbox[1]
        return r[0] + dx, r[1] + dy, r[2] + dx, r[3] + dy

    def shapes(self, layer: str) -> list[Rect]:
        return [self.translate(s) for s in self.macro.shapes[layer]]


class Router:
    def __init__(self, name: str) -> None:
        self.name = name
        self.instances: dict[str, Instance] = {}
        self.nets: dict[str, list[Pin]] = {}
        self.ports: dict[str, Pad] = {}
        self.segs: list[tuple[str, str, Rect]] = []
        self.vias: list[tuple[str, str, tuple[float, float]]] = []
        self.columns: list[tuple[float, float, float, str, float]] = []
        self.obstacles = {layer: db.Region() for layer in GDS}

    def place(self, macro: Macro, name: str, x: float, y: float) -> None:
        if name in self.instances:
            raise ValueError(f"Duplicate instance {name}")
        cell = self.instances[name] = Instance(macro, x, y)
        for layer, region in self.obstacles.items():
            for shape in cell.shapes(layer):
                region.insert(box(shape))

    def add_net(self, net: str, pins: list[Pin]) -> None:
        if net in self.nets or not pins:
            raise ValueError(f"Duplicate or empty net {net}")
        self.nets[net] = pins

    def pin(self, inst: str, p: str) -> Pad:
        cell = self.instances[inst]
        layer, pad = cell.macro.pins[p]
        return layer, cell.translate(pad)

    def connected_pin_metal(self, inst: str, p: str, layer: str) -> list[Rect]:
        source, pad = self.pin(inst, p)
        if source != layer:
            return []
        return connected_to(pad, self.instances[inst].shapes(layer), 0.005)

    def rail(self, net: str) -> list[Rect]:
        return [s for inst, p in self.nets[net] for s in self.connected_pin_metal(inst, p, "metal1")]

    def via(self, net: str, via: str, x: float, y: float) -> None:
        if not (db.Region(box(cut(via, x, y))) & self.obstacles[via]).is_empty():
            raise ValueError(f"{net} {via} at {x}, {y} overlaps a cell via")
        self.vias.append((net, via, (x, y)))

    def conflict(self, net: str, layer: str, wire: Rect, allow: Sequence[Rect]) -> str | None:
        if wire[0] >= wire[2] or wire[1] >= wire[3]:
            return "wire needs positive width and height"
        distance = SPACING[layer]
        hits = db.Region(box(wire, distance)) & self.obstacles[layer]
        for poly in hits.each():
            hit = rect(poly.bbox())
            if not any(gap(hit, p) < 0 for p in allow):
                return f"obstructed by cell at {hit}"
        if layer == "metal3" and not (db.Region(box(wire, 1.5)) & self.obstacles["capm"]).is_empty():
            return "too close to capacitor"

        nearby = []
        for name, metal, s in self.segs:
            if metal != layer:
                continue
            if name == net:
                nearby.append(s)
            elif gap(wire, s) < distance:
                return f"too close to {name} at {s}"
        # Ignore shapes in this same continuous piece of conductor.
        connected_to(wire, nearby)
        if any(gap(wire, s) < distance for s in nearby):
            return "gap below minimum spacing"
        return None

    def add_seg(
        self, net: str, layer: str, wire: Rect, pins: Sequence[Rect] = (), metal: Sequence[Rect] = ()
    ) -> None:
        problem = self.conflict(net, layer, wire, [*pins, *metal])
        if problem:
            raise ValueError(f"{net} {layer} {wire} {problem}")
        self.segs.append((net, layer, wire))

    def column(self, x: float, y0: float, y1: float, net: str, allow: Sequence[Rect]) -> float:
        for old, lo, hi, owner, _ in self.columns:
            if net == owner and abs(old - x) < 1 and y0 <= hi + 0.01 and y1 >= lo - 0.01:
                return old
        for dx in (0.0, -0.9, 0.9, -1.8, 1.8, -2.7, 2.7, -3.6, 3.6, -4.5, 4.5, -5.4, 5.4):
            cx = x + dx
            if not 0.5 <= cx <= 289.5:
                continue
            if any(
                owner != net and abs(cx - old) < 0.6 + hw and y0 <= hi and y1 >= lo
                for old, lo, hi, owner, hw in self.columns
            ):
                continue
            if not self.conflict(net, "metal3", (cx - 0.25, y0, cx + 0.25, y1), allow):
                self.columns.append((cx, y0, y1, net, 0.25))
                return cx
        raise ValueError(f"{net} has no free column near {x}")

    def vertical(self, net: str, x: float, y0: float, y1: float, pins: Sequence[Rect]) -> None:
        self.add_seg(net, "metal3", (x - 0.25, min(y0, y1), x + 0.25, max(y0, y1)), pins)

    def check_connections(self, order: Sequence[str]) -> None:
        """Follow each wire through adjacent metal layers to its declared pins."""
        if sorted(order) != sorted(self.ports) or self.ports.keys() - self.nets.keys():
            raise ValueError("Port list does not match the named nets")
        pins = [pin for net in self.nets.values() for pin in net]
        expected = [(i, p) for i, cell in self.instances.items() for p in cell.macro.pins]
        if sorted(pins) != sorted(expected):
            raise ValueError("Missing, repeated or unknown pins")
        if {n for n, _, _ in self.segs} != self.nets.keys() or any(n not in self.nets for n, _, _ in self.vias):
            raise ValueError("Routed nets do not match the schematic")
        for net, ends in self.nets.items():
            metal = [(layer, s) for n, layer, s in self.segs if n == net]
            if net in self.ports:
                layer, pad = self.ports[net]
                if not any(lay == layer and gap(pad, s) < 0 for lay, s in metal):
                    raise ValueError(f"{net} port misses the metal")
            shapes: list[tuple[tuple[str, ...], Rect]] = [((lay,), s) for lay, s in metal]
            for inst, pin in ends:
                layer, pad = self.pin(inst, pin)
                shapes.append(((layer,), pad))
                # The ring's output pads already carry a via inside the cell.
                for via, pair in VIA_LAYERS.items():
                    if layer in pair:
                        for site in self.instances[inst].shapes(via):
                            if gap(site, pad) < 0:
                                shapes.append((pair, site))
            # A stack of contacts may share an intermediate metal pad.
            sites = [(VIA_LAYERS[v], cut(v, x, y)) for n, v, (x, y) in self.vias if n == net]
            shapes.extend(sites)
            for pair, site in sites:
                for layer in pair:
                    if not any(layers != pair and layer in layers and gap(site, s) < 0 for layers, s in shapes):
                        raise ValueError(f"{net} via at {site} misses {layer}")
            connected = [shapes.pop()]
            for layers, here in connected:
                for item in shapes[:]:
                    others, other = item
                    if gap(here, other) <= 0 and any(layer in others for layer in layers):
                        connected.append(item)
                        shapes.remove(item)
            if shapes:
                raise ValueError(f"{net} is open near {shapes[0]}")

    def stack_up(self, net: str, colx: float, bandy: float, own: Sequence[Rect] = ()) -> None:
        self.add_seg(net, "metal4", (colx - 0.8, bandy - 0.8, colx + 0.8, bandy + 0.8), own)
        self.via(net, "via3", colx, bandy)
        self.via(net, "via4", colx, bandy)

    def route_m4_pin(
        self, net: str, inst: str, p: str, bandy: float, colx: float | None = None, via_dx: float = 0.0
    ) -> None:
        lay, pr = self.pin(inst, p)
        if lay != "metal4":
            raise ValueError(f"{inst}.{p} is on {lay}")
        pcx = (pr[0] + pr[2]) / 2
        pcy = (pr[1] + pr[3]) / 2
        conn = self.connected_pin_metal(inst, p, "metal4")
        if colx is None:
            colx = pcx
        vx = pcx + via_dx
        if abs(via_dx) > 0.01:
            self.add_seg(net, "metal4", (min(pcx, vx) - 0.1, pcy - 0.2, max(pcx, vx) + 0.1, pcy + 0.2), (pr,), conn)
        self.via(net, "via3", vx, pcy)
        self.add_seg(net, "metal3", (vx - 0.25, pcy - 0.25, vx + 0.25, pcy + 0.25), (pr,))
        c = self.column(colx, min(pcy, bandy), max(pcy, bandy), net, allow=[pr, *conn])
        self.add_seg(net, "metal3", (min(c, vx) - 0.25, pcy - 0.25, max(c, vx) + 0.25, pcy + 0.25), (pr,))
        self.vertical(net, c, pcy, bandy, (pr,))
        self.stack_up(net, c, bandy, (pr,))

    def route_m3_pin(
        self,
        net: str,
        inst: str,
        p: str,
        bandy: float,
        colx: float | None = None,
        jog_dy0: float = -0.15,
        jog_dy1: float = 0.15,
    ) -> None:
        lay, pr = self.pin(inst, p)
        if lay != "metal3":
            raise ValueError(f"{inst}.{p} is on {lay}")
        pcx = (pr[0] + pr[2]) / 2
        pcy = (pr[1] + pr[3]) / 2
        conn = self.connected_pin_metal(inst, p, "metal3")
        if colx is None:
            colx = pcx
        c = self.column(colx, min(pcy, bandy), max(pcy, bandy), net, allow=[pr, *conn])
        jw0 = min(c, pr[0]) - (0.35 if c < pr[0] else 0.0)
        jw1 = max(c, pr[2]) + (0.35 if c > pr[2] else 0.0)
        self.add_seg(net, "metal3", (jw0, pcy + jog_dy0, jw1, pcy + jog_dy1), (pr,), conn)
        self.vertical(net, c, pcy, bandy, (pr,))
        self.stack_up(net, c, bandy, (pr,))

    def route_m2_pin(self, net: str, inst: str, p: str, bandy: float, colx: float, *, to_m4: bool = False) -> None:
        lay, pr = self.pin(inst, p)
        if lay != "metal2":
            raise ValueError(f"{inst}.{p} is on {lay}")
        pcx = (pr[0] + pr[2]) / 2
        pcy = (pr[1] + pr[3]) / 2
        self.via(net, "via2", pcx, pcy)
        self.add_seg(net, "metal3", (pcx - 0.25, pcy - 0.25, pcx + 0.25, pcy + 0.25), (pr,))
        c = self.column(colx, min(pcy, bandy), max(pcy, bandy), net, allow=(pr,))
        if abs(c - pcx) > 0.01:
            self.add_seg(net, "metal3", (min(c, pcx) - 0.25, pcy - 0.25, max(c, pcx) + 0.25, pcy + 0.25), (pr,))
        self.vertical(net, c, pcy, bandy, (pr,))
        if to_m4:
            self.add_seg(net, "metal4", (c - 0.25, bandy - 0.25, c + 0.25, bandy + 0.25), (pr,))
            self.via(net, "via3", c, bandy)
        else:
            self.stack_up(net, c, bandy, (pr,))

    def route_m2_south(
        self,
        net: str,
        inst: str,
        colx: float,
        trunky: float,
        via_dy: float = 0.0,
        run_y: float | None = None,
        via_dx: float = 0.0,
    ) -> None:
        lay, pr = self.pin(inst, net)
        pcx = (pr[0] + pr[2]) / 2
        pcy = (pr[1] + pr[3]) / 2
        vy = pcy + via_dy
        ry = pcy if run_y is None else run_y
        vxx = pcx + via_dx
        conn = self.connected_pin_metal(inst, net, lay)
        if lay == "metal2":
            if abs(via_dy) > 0.01 or abs(via_dx) > 0.01:
                self.add_seg(net, "metal2", (pr[2], pcy - 0.07, vxx + 0.15, pcy + 0.07), (pr,), conn)
            if abs(via_dy) > 0.01:
                self.add_seg(net, "metal2", (vxx - 0.15, pcy, vxx + 0.15, vy), (pr,), conn)
            self.via(net, "via2", vxx, vy)
            self.add_seg(net, "metal3", (vxx - 0.25, vy - 0.25, vxx + 0.25, vy + 0.25), (pr,))
            if abs(ry - vy) > 0.01:
                self.add_seg(net, "metal3", (vxx - 0.25, min(vy, ry), vxx + 0.25, max(vy, ry)), (pr,))
            x0 = vxx
        else:
            x0 = pr[0]
        self.add_seg(net, "metal3", (x0, ry - 0.25, colx + 0.25, ry + 0.25), (pr,), conn if lay == "metal3" else ())
        self.vertical(net, colx, trunky, ry, (pr,))
        self.via(net, "via2", colx, trunky)
        self.via(net, "via1", colx, trunky)

    def route_controls(self) -> None:
        for inst, x in RING_X.items():
            for offset, net in enumerate(("rst", "ref_qp", "rstb", "ref_qn")):
                col = x + 64 + 1.5 * offset
                if net == "ref_qp":
                    self.route_m2_south(net, inst, col, TRUNKS[net], run_y=17.65, via_dx=0.9, via_dy=0.35)
                else:
                    self.route_m2_south(net, inst, col, TRUNKS[net])

    def route_monitor(self, net: str, inst: str, p: str) -> None:
        _, pr = self.pin(inst, p)
        links = self.instances[inst].shapes("via3")
        conn4 = [
            s for s in self.instances[inst].shapes("metal4") if any(gap(s, v) < 0 and gap(pr, v) < 0 for v in links)
        ]
        vx = (pr[0] + pr[2]) / 2
        self.add_seg(net, "metal4", (vx - 0.5, 17.0, vx + 0.2, 28.0), (pr,), conn4)
        self.add_seg(net, "metal4", (vx - 0.8, 26.4, vx + 0.8, 28.0), (pr,), conn4)
        self.via(net, "via4", vx, 27.2)
        if p == "qn":
            ex = {"X00": 5.0, "X10": 74.0, "X01": 144.0, "X11": 214.0}[inst]
            self.add_seg(net, "metal5", (ex - 0.8, 26.4, vx + 0.8, 28.0), (pr,))
            self.add_seg(net, "metal5", (ex - 0.8, 1.0, ex + 0.8, 28.0), (pr,))
            self.ports[net] = ("metal5", (ex - 0.8, 1.0, ex + 0.8, 2.6))
        else:
            ex = {"X00": 69.5, "X10": 139.5, "X01": 209.5, "X11": 279.5}[inst]
            self.add_seg(net, "metal5", (min(vx, ex) - 0.8, 26.4, max(vx, ex) + 0.8, 28.0), (pr,))
            self.via(net, "via4", ex, 27.2)
            self.add_seg(net, "metal4", (ex - 0.8, 26.4, ex + 0.8, 28.0), (pr,))
            self.add_seg(net, "metal4", (ex - 0.25, 8.0, ex + 0.25, 28.0), (pr,))
            self.via(net, "via3", ex, 8.0)
            self.add_seg(net, "metal3", (ex - 0.25, 1.0, ex + 0.25, 8.25), (pr,))
            self.ports[net] = ("metal3", (ex - 1.0, 1.0, ex + 1.0, 2.0))

    def write(self, order: Sequence[str], commands: str) -> None:
        self.check_connections(order)
        lines = [HEADER, f"cellname create {self.name}", f"load {self.name}"]
        for name, (macro, x, y) in self.instances.items():
            lines.extend(
                [
                    f"gds read ../../layout/{macro.name}.gds",
                    f"load {self.name}",
                    f"box values {x:.3f}um {y:.3f}um {x:.3f}um {y:.3f}um",
                    f"getcell {macro.name}",
                    f"identify {name}",
                ]
            )
        lines.extend([f"load {self.name}", PROCS])
        for net, layer, (x0, y0, x1, y1) in self.segs:
            lines.append(f"# net:{net} {layer} ({x0:.2f},{y0:.2f})-({x1:.2f},{y1:.2f})")
            lines.append(f"paint_rect {layer} {x0:.3f} {y0:.3f} {x1:.3f} {y1:.3f}")
        for net, via, (x, y) in self.vias:
            lines.append(f"# net:{net} {via} ({x:.3f},{y:.3f})")
            lines.append(f"put_{via} {x:.3f} {y:.3f}")
        for idx, name in enumerate(order, 1):
            layer, (x0, y0, x1, y1) = self.ports[name]
            lines.append(f"put_port {name} {layer} {x0:.3f} {y0:.3f} {x1:.3f} {y1:.3f} {idx}")
        OUT.mkdir(parents=True, exist_ok=True)
        (OUT / f"build_{self.name}.tcl").write_text("\n".join([*lines, commands]) + "\n")
        print(f"{self.name} in {OUT} | {len(self.nets)} nets, {len(self.segs)} wires, {len(self.vias)} vias")

    def reference(
        self, order: Sequence[str], instances: list[str], files: list[str], *, flatten: bool = False
    ) -> None:
        """Use each leaf's SPICE terminal order and the declared nets for both references."""
        leaves = "".join((HERE / f"ref_{file}.spice").read_text() + "\n" for file in files)
        # The hierarchy extracted by Magic sees the driver as a single cell.
        driver = (HERE / "ref_quad_buf.spice").read_text()
        head, _, body = driver.partition(".subckt ps_boost")
        block, _, _ = body.partition(".ends ps_boost")
        leaves += head + "\n.subckt ps_quad_buf" + block + ".ends ps_quad_buf\n"
        library: dict[str, tuple[list[str], list[str]]] = {}
        for part in (leaves + driver).split(".subckt ")[1:]:
            title, *devices = part.split(".ends", 1)[0].splitlines()
            name, *pins = title.split()
            library[name] = (pins, [s for line in devices if (s := line.strip()) and not s.startswith("*")])
        if sorted(instances) != sorted(self.instances):
            raise ValueError("Inconsistent schematic instances")
        wiring = {pin: net for net, pairs in self.nets.items() for pin in pairs}
        flat: list[str] = []

        def expand(inst: str, cell: str, actual: list[str]) -> None:
            terminals, body = library[cell]
            mapping = dict(zip(terminals, actual, strict=True))
            for line in body:
                dev, *params = line.split()
                path = f"{inst}/{dev}"
                if params[-1] in library:
                    expand(path, params[-1], [mapping.get(n, f"{inst}/{n}") for n in params[:-1]])
                else:
                    end = next(i for i, s in enumerate(params) if s.startswith("sky130"))
                    wires = [mapping.get(n, f"{inst}/{n}") for n in params[:end]]
                    flat.append(" ".join([path, *wires, *params[end:]]))

        top = f".subckt {self.name} " + " ".join(order)
        bottom = f".ends {self.name}\n"
        comment = f"* Golden hierarchical LVS reference for {self.name}"
        if flatten:
            comment += " (router-generated)."
        schematic = [comment, top]
        # This particular extraction orders the ring pins differently in the hierarchy.
        ring_cell = "mim_ring_osc4"
        ring_order = "ip in shil_in ref_qp ref_qn qp qn rst vdd vbias rstb vss"
        if flatten:
            leaves = leaves.replace(
                ".subckt " + ring_cell + " " + " ".join(library[ring_cell][0]),
                ".subckt " + ring_cell + " " + ring_order,
            )
        for inst in instances:
            cell = self.instances[inst].macro.name
            label = inst if inst.startswith("X") else "X" + inst
            pins = library[cell][0]
            if flatten:
                if inst.startswith("D"):
                    label = "XDN" + inst[1:]
                expand(label, cell, [wiring[inst, p] for p in pins])
                if cell == ring_cell:
                    pins = ring_order.split()
            schematic.append(" ".join([label, *(wiring[inst, p] for p in pins), cell]))
        (OUT / f"ref_{self.name}_lvs.spice").write_text(leaves + "\n".join([*schematic, bottom]))
        if flatten:
            title = f"* Golden FLAT LVS reference for {self.name} (router-generated, inlined)."
            (OUT / f"ref_{self.name}_flat.spice").write_text("\n".join([title, top, *flat, bottom]))


HEADER = """# Auto-generated by gds_grid_router.py (obstruction-aware, validated).
# Layer discipline: M3 horizontal / M4 vertical / M5 jumpers+power.
tech unlock *
"""
PROCS = (
    """
proc paint_rect {layer x1 y1 x2 y2} {
    box values ${x1}um ${y1}um ${x2}um ${y2}um
    paint $layer
}
"""
    + "".join(
        f"""proc put_{via} {{cx cy}} {{
    box values [expr {{$cx - {size / 2:.2f}}}]um [expr {{$cy - {size / 2:.2f}}}]um [expr {{$cx + {size / 2:.2f}}}]um [expr {{$cy + {size / 2:.2f}}}]um
    sky130::{via}_draw
}}
"""
        for via, size in VIA_BOX.items()
    )
    + """proc put_port {name layer x1 y1 x2 y2 port_idx} {
    box values ${x1}um ${y1}um ${x2}um ${y2}um
    label $name c $layer
    port make $port_idx
}
"""
)
ring = Macro(
    "mim_ring_osc4",
    {
        "ip": ("metal3", (0.34, 17.09, 1.20, 17.41)),
        "in": ("metal3", (44.00, 17.84, 44.80, 18.16)),
        "qp": ("metal3", (21.60, 14.84, 22.50, 15.16)),
        "qn": ("metal3", (14.04, 16.34, 14.90, 16.66)),
        "vbias": ("metal2", (0.00, 1.465, 0.80, 1.785)),
        "shil_in": ("metal4", (0.00, 18.60, 0.80, 19.00)),
        "ref_qp": ("metal2", (48.00, 6.84, 48.80, 7.16)),
        "ref_qn": ("metal2", (57.20, 11.74, 58.00, 12.06)),
        "rst": ("metal2", (48.00, 6.33, 48.80, 6.65)),
        "rstb": ("metal3", (57.20, 9.50, 58.00, 9.84)),
        "vdd": ("metal1", (0.00, 14.90, 0.80, 15.70)),
        "vss": ("metal1", (0.00, 0.20, 0.80, 1.00)),
    },
)
quad = Macro(
    "ps_quad_buf",
    {
        "in": ("metal2", (2.00, 5.94, 2.80, 6.26)),
        "out": ("metal2", (32.84, 4.74, 33.60, 5.06)),
        "vdd": ("metal1", (0.00, 12.90, 0.80, 13.70)),
        "vss": ("metal1", (0.00, 0.20, 0.80, 1.00)),
    },
)
RING_X = {"X00": 10.0, "X10": 80.0, "X01": 150.0, "X11": 220.0}
NODES = ["N00", "N10", "N01", "N11"]
RING_OF = {"N00": "X00", "N10": "X10", "N01": "X01", "N11": "X11"}
EDGE_DEF = [
    ("E0", "N00", "N10"),
    ("E1", "N10", "N11"),
    ("E2", "N11", "N01"),
    ("E3", "N01", "N00"),
    ("E4", "N00", "N11"),
    ("E5", "N10", "N01"),
]
TRUNKS = {"rst": 1.35, "rstb": 1.85, "ref_qp": 2.35, "ref_qn": 2.85}
