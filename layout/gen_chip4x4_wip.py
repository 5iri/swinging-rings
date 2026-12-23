#!/usr/bin/env python3
"""Reproduce an abandoned 4 × 4 floorplan and list its routing conflicts.

The original plan has 625 conflicts. Stop before emitting a build when any remain.
This is separate from the later GDS examined by check_top.py.
"""

import math
from pathlib import Path

BASE = Path(__file__).resolve().parent
OUT = BASE.parent / ".local" / "layout"

Point = tuple[float, float]
Paint = tuple[str, float, float, float, float, str]


# topology (independent of layout)
def osc_index(r: int, c: int) -> int:
    return r * 4 + c


EDGES = []
for r in range(4):
    for c in range(4):
        i = osc_index(r, c)
        for dr, dc in ((0, 1), (1, 0), (1, 1), (1, -1)):
            r2, c2 = r + dr, c + dc
            if 0 <= r2 < 4 and 0 <= c2 < 4:
                j = osc_index(r2, c2)
                EDGES.append((min(i, j), max(i, j)))
EDGES = sorted(set(EDGES))
assert len(EDGES) == 42, len(EDGES)
DEG = {i: 0 for i in range(16)}
for a, b in EDGES:
    DEG[a] += 1
    DEG[b] += 1
DUM = {i: 8 - DEG[i] for i in range(16)}
assert sum(DUM.values()) == 44, sum(DUM.values())
assert all(v >= 0 for v in DUM.values())
QUAD = {0: [0, 1, 4, 5], 1: [2, 3, 6, 7], 2: [8, 9, 12, 13], 3: [10, 11, 14, 15]}
QOF = {}
for q, members in QUAD.items():
    for i in members:
        QOF[i] = q


def nip(i: int) -> str:
    return f"nip{i}"


def nin(i: int) -> str:
    return f"nin{i}"


def nqp(i: int) -> str:
    return f"nqp{i}"


def nqn(i: int) -> str:
    return f"nqn{i}"


ENDPOINTS: dict[int, list[tuple[int, str]]] = {i: [] for i in range(16)}
for e, (a, b) in enumerate(EDGES):
    ENDPOINTS[a].append((e, "A"))
    ENDPOINTS[b].append((e, "B"))
REFN = {"ip": "ref_ip", "in": "ref_in", "qp": "ref_qp", "qn": "ref_qn"}

# placement
OX0, OY0, PX, PY = 80.0, 160.0, 112.0, 96.0


def opos(i: int) -> Point:
    return (OX0 + (i % 4) * PX, OY0 + (i // 4) * PY)


EX0, EY0, EPX, EPY = 640.0, 160.0, 44.0, 84.0


def epos(e: int) -> Point:
    return (EX0 + (e % 6) * EPX, EY0 + (e // 6) * EPY)


REF_XY = (150.0, 40.0)
BUF_X = [466.0, 506.0, 546.0, 586.0]
BUF_Y = 24.0
BLANE = [622.0, 626.0, 630.0, 634.0]
QLANE = {0: [146.0], 1: [260.0, 380.0], 2: [148.0], 3: [262.0, 382.0]}
# south dummy row: programmatic dx avoiding grid lanes, refclk bands, drops, margins
_BLOCKX = [
    143.0,
    147.0,
    270.0,
    272.0,
    390.0,
    392.0,
    476.0,
    478.0,
    120.0,
    329.0,
    145.0,
    337.0,
    110.0,
    112.0,
    114.0,
    136.0,
    141.0,
    172.05,
    210.0,
    30.0,
    32.0,
    144.0,
    150.0,
    270.0,
    276.0,
    388.0,
    396.0,
    484.0,
    490.0,
    100.0,
    200.0,
    310.0,
    209.5,
    211.0,
    213.0,
    215.0,
    140.0,
    142.0,
]
for _i in range(16):
    _ox = OX0 + (_i % 4) * PX
    for _o in (-6.0, -9.0, -3.0, 0.77, 22.05, -12.0, -15.0, -19.0, -22.0, -25.5):
        _BLOCKX.append(_ox + _o)
    _BLOCKX.append(57.0)
DSLOTS = []
for _ey in (210.0, 228.0, 294.0, 312.0, 378.0, 396.0):
    DSLOTS.append((933.0, _ey))
_BANDS = [(128.0, 143.0), (224.0, 236.0), (320.0, 333.0), (416.0, 428.0)]
_BLOCKX += [(lo + hi) / 2 for lo, hi in _BANDS]
_south: list[float] = []
_dx = 170.0
while len(_south) < 22 and _dx < 600.0:
    _ok = True
    if _south and _dx - _south[-1] < 13.5:
        _ok = False
    for _o in (0.8, 1.85):
        for _b in _BLOCKX:
            if abs(_dx + _o - _b) < 1.2:
                _ok = False
    for _a, _b in _BANDS:
        if _dx < _b + 1.2 and _dx + 14.0 > _a - 1.2:
            _ok = False
    if _ok:
        _south.append(_dx)
    _dx += 0.5
assert len(_south) >= 22, "south slots short"
DSLOTS += [(_x, 66.0) for _x in _south[:22]]
_ndx = 170.0
_nlist: list[float] = []
_LXLANE = []
for _ox in (80.0, 192.0, 304.0, 416.0):
    _LXLANE += [
        _ox - 9.0,
        _ox - 6.0,
        _ox - 3.0,
        _ox - 1.0,
        _ox + 0.77,
        _ox + 14.47,
        _ox + 22.05,
        _ox + 44.4,
        _ox + 48.4,
        _ox + 57.6,
        _ox + 58.8,
        _ox + 60.0,
        _ox - 19.0,
        _ox - 22.0,
        _ox - 25.5,
    ]
_LXLANE += [76.0]
_GAPS = [(138.0, 192.0), (250.0, 304.0), (362.0, 416.0)]
while len(_nlist) < 22 and _ndx < 600.0:
    _ok = True
    for _b in (120.0, 146.0, 148.0, 260.0, 262.0, 380.0, 382.0, 143.0, 270.0, 390.0, 476.0) + tuple(_LXLANE):
        if abs(_ndx + 0.8 - _b) < 1.2 or abs(_ndx + 1.85 - _b) < 1.2:
            _ok = False
    if _nlist and _ndx - _nlist[-1] < 15.0:
        _ok = False
    if _ok:
        _nlist.append(_ndx)
    _ndx += 1.0
assert len(_nlist) >= 22, len(_nlist)
for _dx in _nlist[:22]:
    DSLOTS.append((_dx, 580.0))
REFDSLOTS = [(36.0 + j * 17.0, 66.0) for j in range(7)] + [(30.0, 66.0)]
slot_used = [False] * len(DSLOTS)
DUMPOS: dict[tuple[int, int], Point] = {}
_SOUTH = [s for s in range(len(DSLOTS)) if DSLOTS[s][1] < 100.0]
_NORTH = [s for s in range(len(DSLOTS)) if DSLOTS[s][1] > 500.0]
_EAST = [s for s in range(len(DSLOTS)) if 100.0 <= DSLOTS[s][1] <= 500.0 and DSLOTS[s][0] > 800.0]


def _assign_near(cx0: float, cy0: float, pool: list[int]) -> Point:
    best, bd = None, 1e18
    for s in pool:
        if slot_used[s]:
            continue
        sx, sy = DSLOTS[s]
        d = abs(sx + 7.0 - cx0) + abs(sy + 22.0 - cy0)
        if d < bd:
            bd, best = d, s
    assert best is not None, "slot pool exhausted"
    slot_used[best] = True
    return DSLOTS[best]


for i in range(16):
    ox, oy = opos(i)
    cx0, cy0 = ox + 29.0, oy + 10.0
    row = i // 4
    for k in range(DUM[i]):
        if row == 0:
            DUMPOS[(i, k)] = _assign_near(cx0, cy0, _SOUTH)
        elif row == 1:
            DUMPOS[(i, k)] = _assign_near(cx0, cy0, _EAST)
        else:
            DUMPOS[(i, k)] = _assign_near(cx0, cy0, _NORTH)
assert sum(slot_used) == 44
# group grid dummies by (osc, rail, lane-x, slot-row): per-slot spans never overlap
DUMGROUPS: dict[tuple[int, int, float, float], list[Point]] = {}  # (i, rail, laneX, slotY) -> [(dx,dy)]
for (i, _), (dx, dy) in DUMPOS.items():
    for rail in (0, 1):
        DUMGROUPS.setdefault((i, rail, dx, dy), []).append((dx, dy))

# streets / tracks
STREETS = {
    "SMS": (114.0, 158.0),
    "S01": (180.0, 256.0),
    "S12": (276.0, 352.0),
    "S23": (372.0, 448.0),
    "NMS": (468.0, 512.0),
    "ETOP": (712.0, 746.0),
}
BSTREETS = {}
for r in range(7):
    yb = EY0 + r * EPY
    BSTREETS[r] = (yb + 44.66 + 1.0, yb + EPY - 1.0)


def street_range(s: str) -> Point:
    if s in STREETS:
        return STREETS[s]
    return BSTREETS[int(s[1:])]


street_tracks: dict[str, dict[str, float]] = {}
_FIXED_M3Y = []
for _r in range(7):
    _ey = EY0 + _r * EPY
    _FIXED_M3Y += [_ey + 43.5, _ey + 0.3, _ey + 0.8, _ey + 1.1]
for _r in range(4):
    _oy = OY0 + _r * PY
    _FIXED_M3Y += [
        _oy + 6.49,
        _oy + 9.67,
        _oy + 1.625,
        _oy + 7.0,
        _oy + 11.9,
        _oy + 15.0,
        _oy + 16.5,
        _oy + 17.25,
        _oy + 18.0,
        _oy + 18.8,
        _oy + 7.2,
        _oy + 8.0,
        _oy + 10.2,
    ]
_FIXREF = REF_XY[1]
_FIXED_M3Y += [
    _FIXREF + 6.49,
    _FIXREF + 9.67,
    _FIXREF + 1.625,
    _FIXREF + 7.2,
    _FIXREF + 12.1,
    _FIXREF + 17.25,
    _FIXREF + 18.0,
    _FIXREF + 57.25,
    _FIXREF + 58.0,
]


def alloc_TY(s: str, net: str) -> float:
    d = street_tracks.setdefault(s, {})
    if net in d:
        return d[net]
    y0, y1 = street_range(s)
    base = math.floor(y0) + 0.5 if s.startswith("B") else y0
    n = len(d)
    ty = base + 1.0 + n * 1.0
    # global different-net spacing: no two TYs within 0.7 (M3 w0.4 + 0.3 spc)
    guard = 0
    while any(abs(ty - _yy) < 0.7 for _dd in street_tracks.values() for _yy in _dd.values()) or any(
        abs(ty - _yf) < 0.7 for _yf in _FIXED_M3Y
    ):
        ty += 1.0
        guard += 1
        assert guard < 200, f"street {s} overflow ({net})"
    assert ty + 0.5 < y1, f"street {s} overflow ({net})"
    d[net] = ty
    return ty


def alloc_TY_RNG(s: str, net: str, ylo: float, yhi: float) -> float:
    d = street_tracks.setdefault(s, {})
    if net in d:
        return d[net]
    y0, y1 = street_range(s)
    lo = max(y0 + 1.0, ylo)
    ty = lo
    guard = 0
    while any(abs(ty - _yy) < 0.7 for _dd in street_tracks.values() for _yy in _dd.values()) or any(
        abs(ty - _yf) < 0.7 for _yf in _FIXED_M3Y
    ):
        ty += 1.0
        guard += 1
        assert guard < 200, f"street {s} overflow ({net})"
    assert ty + 0.5 < min(y1, yhi + 0.5), f"street {s} overflow ({net})"
    d[net] = ty
    return ty


m5_tracks = iter(520.0 + k * 3.6 for k in range(64))

# paint tracker
painted: list[Paint] = []


def reg(layer: str, x0: float, y0: float, x1: float, y1: float, net: str) -> None:
    if x0 > x1:
        x0, x1 = x1, x0
    if y0 > y1:
        y0, y1 = y1, y0
    painted.append((layer, x0, y0, x1, y1, net))


T = []


def paint_rect(layer: str, x0: float, y0: float, x1: float, y1: float, net: str) -> None:
    reg(layer, x0, y0, x1, y1, net)
    T.append(f"paint_rect {layer} {x0:.3f} {y0:.3f} {x1:.3f} {y1:.3f}")


def via(kind: str, cx: float, cy: float, net: str, size: float | None = None) -> None:
    mp = {
        "via1": ("metal1", "metal2", 0.32),
        "via2": ("metal2", "metal3", 0.34),
        "via3": ("metal3", "metal4", 0.55),
        "via4": ("metal4", "metal5", 1.60),
    }
    l1, l2, isl = mp[kind]
    s = size if size else isl
    h = s / 2.0
    reg(l1, cx - h, cy - h, cx + h, cy + h, net)
    reg(l2, cx - h, cy - h, cx + h, cy + h, net)
    T.append(f"box values {cx - h:.3f}um {cy - h:.3f}um {cx + h:.3f}um {cy + h:.3f}um")
    T.append(f"sky130::{kind}_draw")


_SP = {"metal1": 0.07, "metal2": 0.07, "metal3": 0.15, "metal4": 0.15, "metal5": 0.40}


def check_paint() -> list[str]:
    errs = []
    layers: dict[str, list[Paint]] = {}
    for p in painted:
        layers.setdefault(p[0], []).append(p)
    for layer, rects in layers.items():
        if layer not in _SP:
            continue
        m = _SP[layer] / 2.0
        rects = sorted(rects, key=lambda r: r[1])
        active: list[Paint] = []
        for r in rects:
            active = [a for a in active if a[3] + m > r[1] - m]
            for a in active:
                if a[4] + m > r[2] - m and r[4] + m > a[2] - m and a[5] != r[5]:
                    errs.append(
                        f"{layer}: {a[5]}[{a[1]:.2f},{a[2]:.2f},{a[3]:.2f},{a[4]:.2f}] vs {r[5]}[{r[1]:.2f},{r[2]:.2f},{r[3]:.2f},{r[4]:.2f}]"
                    )
            active.append(r)
    return errs


# TCL header/placements
H = []
H.append("load mim_ring_osc4")
H.append("load tile_edge_cell")
H.append("load dummy_load_cell")
H.append("load ps_quad_buf")
H.append("cellname create kuramoto_tile4x4_core")
H.append("load kuramoto_tile4x4_core")
H.append("proc paint_rect {layer x1 y1 x2 y2} {")
H.append("    set lx [expr {min($x1, $x2)}]")
H.append("    set rx [expr {max($x1, $x2)}]")
H.append("    set by [expr {min($y1, $y2)}]")
H.append("    set ty [expr {max($y1, $y2)}]")
H.append("    box values ${lx}um ${by}um ${rx}um ${ty}um")
H.append("    paint $layer")
H.append("}")
H.append("proc put_port {name layer x1 y1 x2 y2 port_idx} {")
H.append("    box values ${x1}um ${y1}um ${x2}um ${y2}um")
H.append("    paint $layer")
H.append("    label $name c $layer")
H.append("    port make $port_idx")
H.append("}")


def place(cell: str, name: str, x: float, y: float) -> None:
    H.append(f"box values {x:.3f}um {y:.3f}um {x:.3f}um {y:.3f}um")
    H.append(f"getcell {cell}")
    H.append(f"identify {name}")


for i in range(16):
    place("mim_ring_osc4", f"R{i}", *opos(i))
place("mim_ring_osc4", "R_REF", *REF_XY)
for e in range(42):
    place("tile_edge_cell", f"E{e}", *epos(e))
for (i, k), (dx, dy) in DUMPOS.items():
    place("dummy_load_cell", f"D{i}_{k}", dx, dy)
for j, (dx, dy) in enumerate(REFDSLOTS):
    place("dummy_load_cell", f"DR{j}", dx, dy)
for q in range(4):
    place("ps_quad_buf", f"Q{q}", BUF_X[q], BUF_Y)


# wire helpers
def m4v(x: float, y0: float, y1: float, net: str) -> None:
    paint_rect("metal4", x - 0.2, y0, x + 0.2, y1, net)


def m3h(y: float, x0: float, x1: float, net: str, w: float = 0.4) -> None:
    paint_rect("metal3", x0, y - w / 2, x1, y + w / 2, net)


def m2h(y: float, x0: float, x1: float, net: str, w: float = 0.4) -> None:
    paint_rect("metal2", x0, y - w / 2, x1, y + w / 2, net)


def m2v(x: float, y0: float, y1: float, net: str, w: float = 0.4) -> None:
    paint_rect("metal2", x - w / 2, y0, x + w / 2, y1, net)


def m3v(x: float, y0: float, y1: float, net: str, w: float = 0.4) -> None:
    paint_rect("metal3", x - w / 2, y0, x + w / 2, y1, net)


def m5h(y: float, x0: float, x1: float, net: str, w: float = 1.6) -> None:
    paint_rect("metal5", x0, y - w / 2, x1, y + w / 2, net)


def m1h(y: float, x0: float, x1: float, net: str, w: float = 0.8) -> None:
    paint_rect("metal1", x0, y - w / 2, x1, y + w / 2, net)


def m1v(x: float, y0: float, y1: float, net: str, w: float = 0.8) -> None:
    paint_rect("metal1", x - w / 2, y0, x + w / 2, y1, net)


def lanes(i: int) -> dict[str, float]:
    ox, oy = opos(i)
    return {
        "in": ox - 6.0,
        "qn": ox - 9.0,
        "shil": ox - 3.0,
        "ip": ox + 0.77,
        "qp": ox + 22.05,
        "outp": ox - 12.0,
        "outn": ox - 15.0,
        "rst": ox - 19.0,
        "rstb": ox - 22.0,
        "vbias": ox - 25.5 if (i % 4) > 0 else 76.0,
    }


def streets_for_row(r: int) -> tuple[str, str]:
    below = ["SMS", "S01", "S12", "S23"][r]
    above = ["S01", "S12", "S23", "NMS"][r]
    return below, above


# coupling (42 edges x 4 rails)
# Array M3 at gap-constrained TY runs toward the bank; short M3 jogs at pin y
# connect pins to dynamically allocated private M4 lanes in inter-column gaps
# (macro-free full height). No bank streets, no TX.
def _alloc_lane(ylo: float, yhi: float, ex: float, net: str) -> float:
    for _k in range(16):
        _x = round(ex + 28.5 + _k * 1.0, 2)
        if _x > ex + 44.0:
            continue
        _ok = True
        for _ll, _x0, _y0, _x1, _y1, _n in painted:
            if _ll != "metal4" or _n == net:
                continue
            if _y0 < yhi + 0.3 and _y1 > ylo - 0.3 and abs((_x0 + _x1) / 2 - _x) < 0.5 + (_x1 - _x0) / 2:
                _ok = False
                break
        if not _ok:
            continue
        return _x
    raise AssertionError("bank lane pool exhausted")


_CPL_RNG = {"S01": (205.0, 243.0), "S12": (289.0, 327.0), "S23": (373.0, 411.0), "NMS": (469.0, 495.0)}


def _cpl_TY(st: str, net: str) -> float:
    if st == "SMS":
        return alloc_TY(st, net)
    lo, hi = _CPL_RNG[st]
    return alloc_TY_RNG(st, net, lo, hi)


for i in range(16):
    ox, oy = opos(i)
    L = lanes(i)
    below, above = streets_for_row(i // 4)
    for n, (e, side) in enumerate(ENDPOINTS[i]):
        st = below if n % 2 == 0 else above
        ex, ey = epos(e)
        if side == "A":
            apx, apy = ex + 0.8, ey + 0.3
            anx, any_ = ex + 1.7, ey + 0.3
        else:
            apx, apy = ex + 26.2, ey + 44.5
            anx, any_ = ex + 27.0, ey + 43.5
        # rail p (osc ip <-> edge ap/bp)
        netp = nip(i)
        tyo = _cpl_TY(st, netp)
        jxp = ox - 3.0
        m3h(oy + 17.25, min(L["ip"], jxp), max(L["ip"], jxp), netp)
        via("via3", jxp, oy + 17.25, netp)
        m4v(jxp, min(oy + 17.25, tyo), max(oy + 17.25, tyo), netp)
        via("via3", jxp, tyo, netp)
        _jy = (ey + 45.5) if side == "A" else (apy + 2.1)
        _lx = _alloc_lane(min(tyo, _jy), max(tyo, _jy), ex, netp)
        m3h(tyo, min(jxp, apx, _lx), max(jxp, apx, _lx), netp)
        via("via3", _lx, tyo, netp)
        m4v(apx, min(apy - 0.2, _jy), max(apy - 0.2, _jy), netp)
        m3h(_jy, min(apx, _lx), max(apx, _lx), netp)
        via("via3", apx, _jy, netp)
        via("via3", _lx, _jy, netp)
        m4v(_lx, min(tyo, _jy), max(tyo, _jy), netp)
        # rail n (osc in <-> edge an/bn)
        netn = nin(i)
        tyo = _cpl_TY(st, netn)
        m3h(oy + 18.0, L["in"], ox + 44.4, netn)
        via("via3", L["in"], oy + 18.0, netn)
        m4v(L["in"], min(oy + 18.0, tyo), max(oy + 18.0, tyo), netn)
        via("via3", L["in"], tyo, netn)
        _lx = _alloc_lane(min(tyo, any_ + 0.2), max(tyo, any_ + 0.2), ex, netn)
        _jy = (any_ + 45.5 - 44.66) if False else ((any_ + 1.3) if side == "A" else (any_ + 4.5))
        m3h(tyo, min(L["in"], anx, _lx), max(L["in"], anx, _lx), netn)
        via("via3", _lx, tyo, netn)
        m4v(anx, min(any_ - 0.2, _jy), max(any_ - 0.2, _jy), netn)
        m3h(_jy, min(anx, _lx), max(anx, _lx), netn)
        via("via3", anx, _jy, netn)
        via("via3", _lx, _jy, netn)
        m4v(_lx, min(tyo, _jy), max(tyo, _jy), netn)

# outputs (qp/qn -> east-margin M4 pads)
# FREEX strictly in east margin (clear of bank macros); M3 TYs constrained
# to bank-gap y so horizontals never cross edge-cell interiors.
_banklx = []
for _c in range(6):
    _ex = EX0 + _c * EPX
    _banklx += [_ex - 16.0 + _t for _t in range(7)]
    _banklx += [_ex + 35.0 + _t for _t in range(7)]
    for _r in range(7):
        _banklx.append(_ex + 26.2 + (_r % 2) * 1.2)
        _banklx.append(_ex + 30.0 + (_r % 2) * 1.2)
FREEX = []
for x in [890.0 + k * 1.0 for k in range(58)]:
    if any(abs(x - _b) < 1.2 for _b in _banklx):
        continue
    if any(abs(x - _b) < 1.2 for _b in (933.8, 934.65)):
        continue
    FREEX.append(float(x))
    if len(FREEX) >= 32:
        break
assert len(FREEX) >= 32, len(FREEX)
_OUT_RNG = {0: (None, None), 1: (205.0, 243.0), 2: (289.0, 327.0), 3: (373.0, 411.0)}
for i in range(16):
    ox, oy = opos(i)
    L = lanes(i)
    below, above = streets_for_row(i // 4)
    st = below
    # qp rail -> output net nqp (west exit: M3 to ox-1, M2 underpass free of s1p)
    net = nqp(i)
    m3h(oy + 15.0, ox + 19.8, ox + 21.7, net)
    via("via2", ox + 20.0, oy + 15.0, net)
    m2h(oy + 15.0, ox - 1.0, ox + 20.0, net)
    via("via2", ox - 1.0, oy + 15.0, net)
    via("via3", ox - 1.0, oy + 15.0, net)
    _lo, _hi = _OUT_RNG[i // 4]
    tyo = alloc_TY_RNG(st, net, _lo, _hi) if _lo is not None and _hi is not None else alloc_TY(st, net)
    m4v(ox - 1.0, min(oy + 15.0, tyo), max(oy + 15.0, tyo), net)
    via("via3", ox - 1.0, tyo, net)
    fx = FREEX[2 * i]
    m3h(tyo, min(ox - 1.0, fx), max(ox - 1.0, fx), net)
    via("via3", fx, tyo, net)
    m4v(fx, tyo, 690.0, net)
    via("via3", fx, 690.0, net)
    # qn rail -> output net nqn (M3 west stub, M4 at lane)
    net = nqn(i)
    m3h(oy + 16.5, L["qn"], ox + 14.47, net)
    via("via3", L["qn"], oy + 16.5, net)
    tyo = alloc_TY_RNG(st, net, _lo, _hi) if _lo is not None and _hi is not None else alloc_TY(st, net)
    m4v(L["qn"], min(oy + 16.5, tyo), max(oy + 16.5, tyo), net)
    via("via3", L["qn"], tyo, net)
    fx = FREEX[2 * i + 1]
    m3h(tyo, min(L["qn"], fx), max(L["qn"], fx), net)
    via("via3", fx, tyo, net)
    m4v(fx, tyo, 690.0, net)
    via("via3", fx, 690.0, net)

# 4-quadrant SHIL
# buffer out (M2) -> M3 -> M4 north in channel-zone lane -> M5 trunk -> quadrant drops
M5TY_SHIL = {}
QSPAN = {0: (68.0, 246.0), 1: (240.0, 438.0), 2: (68.0, 246.0), 3: (240.0, 438.0)}
for q in range(4):
    bx, by = BUF_X[q], BUF_Y
    net = f"shil_q{q}"
    _shjy = by + 3.9 + q * 2.0
    m2v(bx + 33.0, min(by + 4.9, _shjy), max(by + 4.9, _shjy), net)
    via("via2", bx + 33.0, _shjy, net)
    m3h(_shjy, min(bx + 33.0, BLANE[q]), max(bx + 33.0, BLANE[q]), net)
    via("via3", BLANE[q], _shjy, net)
    mty = next(m5_tracks)
    M5TY_SHIL[q] = mty
    m4v(BLANE[q], by + 4.9, mty, net)
    via("via4", BLANE[q], mty, net)
    x0, x1 = QSPAN[q]
    m5h(mty, min(x0, BLANE[q]), max(x1, BLANE[q]), net)
    rails = [(opos(ii)[1] + 18.8, opos(ii)[0]) for ii in QUAD[q]]
    for _lx in QLANE[q]:
        via("via4", _lx, mty, net)
        _rs = [(ry, ox) for (ry, ox) in rails if (ox + 58.0 <= _lx + 0.5) or (ox >= _lx - 0.5)]
        ylo = min(r[0] for r in _rs)
        m4v(_lx, ylo, mty, net)
        for ry, ox in _rs:
            via("via3", _lx, ry, net)
            if ox + 58.0 <= _lx + 0.5:
                m3h(ry, ox + 57.6, _lx, net)
                via("via3", ox + 57.6, ry, net)
            else:
                m3h(ry, _lx, ox + 0.4, net)
                via("via3", ox + 0.4, ry, net)
# shil_clk_in distribution (south band M3 + M2 stubs)
m3h(20.0, 28.0, 760.0, "shil_clk_in", w=0.6)
for q in range(4):
    bx, by = BUF_X[q], BUF_Y
    m2v(bx + 2.4, 20.0, by + 6.1, "shil_clk_in")
    via("via2", bx + 2.4, 20.0, "shil_clk_in")
m2v(30.0, 10.0, 20.0, "shil_clk_in")
# REF shil_in tied to vss: M4 south at x=150.4 (clear lane) + stack to M1 vss rail
m4v(149.5, REF_XY[1] + 0.6, REF_XY[1] + 18.8, "vss")
via("via3", 149.5, REF_XY[1] + 0.6, "vss")
via("via2", 149.5, REF_XY[1] + 0.6, "vss")
via("via1", 149.5, REF_XY[1] + 0.6, "vss")
# array REF inputs: column trunks in clear corridors fed from SMS.
# qp pin (M2): via at pin + M3 branch east to trunk; qn pin (M2): same.
_rqp_ty = alloc_TY("SMS", "ref_qp")
m3h(_rqp_ty, 140.0, 490.0, "ref_qp")
_rqn_ty = alloc_TY("SMS", "ref_qn")
m3h(_rqn_ty, 141.0, 490.0, "ref_qn")
# REF qp/qn pins: via stacks + M3 east out of macro + M4 south/north + SMS join + south ports
via("via2", REF_XY[0] + 48.4, REF_XY[1] + 7.2, "ref_qp")
m3h(REF_XY[1] + 7.2, REF_XY[0] + 48.4, 209.5, "ref_qp")
via("via3", 209.5, REF_XY[1] + 7.2, "ref_qp")
m4v(209.5, 10.0, _rqp_ty, "ref_qp")
via("via3", 209.5, _rqp_ty, "ref_qp")
via("via2", REF_XY[0] + 57.6, REF_XY[1] + 12.1, "ref_qn")
m3h(REF_XY[1] + 12.1, REF_XY[0] + 57.6, 211.0, "ref_qn")
via("via3", 211.0, REF_XY[1] + 12.1, "ref_qn")
m4v(211.0, 10.0, _rqn_ty, "ref_qn")
via("via3", 211.0, _rqn_ty, "ref_qn")
# trunks + branches per column (trunks in inter-column gaps, branches verified clear)
for cx, (txp, txn) in enumerate([(144.0, 150.0), (270.0, 276.0), (388.0, 396.0), (484.0, 490.0)]):
    via("via3", txp, _rqp_ty, "ref_qp")
    m4v(txp, _rqp_ty, opos(12 + cx)[1] + 7.0, "ref_qp")
    via("via3", txn, _rqn_ty, "ref_qn")
    m4v(txn, _rqn_ty, opos(12 + cx)[1] + 11.9, "ref_qn")
    for r in range(4):
        i = r * 4 + cx
        ox, oy = opos(i)
        m2v(ox + 48.4, oy + 7.0, oy + 8.0, "ref_qp")
        via("via2", ox + 48.4, oy + 8.0, "ref_qp")
        via("via3", ox + 48.4, oy + 8.0, "ref_qp")
        m3h(oy + 8.0, min(txp, ox + 48.4), max(txp, ox + 48.4), "ref_qp")
        via("via3", txp, oy + 8.0, "ref_qp")
        m3h(oy + 11.9, min(txn, ox + 57.6), max(txn, ox + 57.6), "ref_qn")
        via("via3", txn, oy + 11.9, "ref_qn")
        via("via2", ox + 57.6, oy + 11.9, "ref_qn")

# REF outputs / misc south routing
# ref_ip / ref_in -> M3 west to margin lanes -> M4 south to pads
m3h(REF_XY[1] + 17.25, 30.0, REF_XY[0] + 0.77, REFN["ip"])
via("via3", REF_XY[0] + 0.77, REF_XY[1] + 17.25, REFN["ip"])
m4v(30.0, 10.0, REF_XY[1] + 17.25, REFN["ip"])
m3h(REF_XY[1] + 18.0, 32.0, REF_XY[0] + 44.4, REFN["in"])
via("via3", 32.0, REF_XY[1] + 18.0, REFN["in"])
m4v(32.0, 10.0, REF_XY[1] + 18.0, REFN["in"])
# REF shil_in tied to vss: macro pin rail is vss; local stub + stack to M1 vss rail
m4v(149.5, REF_XY[1] + 0.6, REF_XY[1] + 18.8, "vss")
via("via3", 149.5, REF_XY[1] + 0.6, "vss")
via("via2", 149.5, REF_XY[1] + 0.6, "vss")
via("via1", 149.5, REF_XY[1] + 0.6, "vss")
# REF rst/rstb/vbias join global M5 trunks (pads at south, M3 jogs at y14/16/18)
via("via2", REF_XY[0] + 48.4, REF_XY[1] + 6.49, "rst")
via("via3", REF_XY[0] + 48.4, REF_XY[1] + 6.49, "rst")
m3h(REF_XY[1] + 6.49, REF_XY[0] + 48.4, 213.0, "rst")
via("via3", 213.0, REF_XY[1] + 6.49, "rst")
m4v(213.0, 14.0, REF_XY[1] + 6.49, "rst")
via("via3", 213.0, 14.0, "rst")
m3h(14.0, 100.0, 213.0, "rst")
via("via3", 100.0, 14.0, "rst")
via("via4", 100.0, 14.0, "rst")
via("via3", REF_XY[0] + 57.6, REF_XY[1] + 9.67, "rstb")
m3h(REF_XY[1] + 9.67, REF_XY[0] + 57.6, 215.0, "rstb")
via("via3", 215.0, REF_XY[1] + 9.67, "rstb")
m4v(215.0, 16.0, REF_XY[1] + 9.67, "rstb")
via("via3", 215.0, 16.0, "rstb")
m3h(16.0, 200.0, 215.0, "rstb")
via("via3", 200.0, 16.0, "rstb")
via("via4", 200.0, 16.0, "rstb")
# REF vbias pin carries vref_bias (per ref netlist); global vbias stays on M5 trunk.
# (No REF-to-trunk connection for vbias.)
# global M5 trunks for rst/rstb/vbias + M5 south ports
for gx, net in ((100.0, "rst"), (200.0, "rstb"), (310.0, "vbias")):
    paint_rect("metal5", gx - 0.8, 10.0, gx + 0.8, 460.0, net)
    reg("metal5", gx - 0.8, 10.0, gx + 0.8, 460.0, net)
# array rst/rstb/vbias: pin via + M4 to row street + M3 to M5 trunk
for i in range(16):
    ox, oy = opos(i)
    L = lanes(i)
    st = streets_for_row(i // 4)[0]
    # rst (M2 pin): via stack at pin, M4 stub to M3 jog y, M3 east out of
    # macro (ip riser blocks vertical), M4 at macro edge to row street, M3 to trunk
    via("via2", ox + 48.4, oy + 6.49, "rst")
    via("via3", ox + 48.4, oy + 6.49, "rst")
    m4v(ox + 48.4, oy + 6.49, oy + 7.2, "rst")
    via("via3", ox + 48.4, oy + 7.2, "rst")
    m3h(oy + 7.2, ox + 48.4, ox + 58.8, "rst")
    via("via3", ox + 58.8, oy + 7.2, "rst")
    ty = alloc_TY(st, "rst")
    m4v(ox + 58.8, min(oy + 7.2, ty), max(oy + 7.2, ty), "rst")
    via("via3", ox + 58.8, ty, "rst")
    via("via4", 100.0, ty, "rst")
    m3h(ty, min(100.0, ox + 58.8), max(100.0, ox + 58.8), "rst")
    via("via3", 100.0, ty, "rst")
    # rstb (M3 pin): via at pin, M4 stub up, M3 east out at pin y, M4 at edge to street, M3 to trunk
    via("via3", ox + 57.6, oy + 9.67, "rstb")
    m4v(ox + 57.6, oy + 9.67, oy + 10.2, "rstb")
    via("via3", ox + 57.6, oy + 10.2, "rstb")
    m3h(oy + 9.67, ox + 57.6, ox + 60.0, "rstb")
    via("via3", ox + 60.0, oy + 9.67, "rstb")
    ty = alloc_TY(st, "rstb")
    m4v(ox + 60.0, min(oy + 9.67, ty), max(oy + 9.67, ty), "rstb")
    via("via3", ox + 60.0, ty, "rstb")
    via("via4", 200.0, ty, "rstb")
    m3h(ty, min(200.0, ox + 60.0), max(200.0, ox + 60.0), "rstb")
    via("via3", 200.0, ty, "rstb")
    # vbias (M2 pin): via at pin, M4 south/north to street, M3 to trunk
    via("via2", ox + 0.4, oy + 1.625, "vbias")
    via("via3", L["vbias"], oy + 1.625, "vbias")
    ty = alloc_TY(st, "vbias")
    m4v(L["vbias"], min(oy + 1.625, ty), max(oy + 1.625, ty), "vbias")
    via("via3", L["vbias"], ty, "vbias")
    via("via4", 310.0, ty, "vbias")
    m3h(ty, min(310.0, L["vbias"]), max(310.0, L["vbias"]), "vbias")
    via("via3", 310.0, ty, "vbias")
# REF vref_bias: M2 west stub + M4 south to pad
m2h(REF_XY[1] + 1.625, 140.0, REF_XY[0] + 0.8, "vref_bias")
via("via2", 140.0, REF_XY[1] + 1.625, "vref_bias")
via("via3", 140.0, REF_XY[1] + 1.625, "vref_bias")
m4v(140.0, 10.0, REF_XY[1] + 1.625, "vref_bias")


# edge config (84 en lines)
# en pins: via2 -> M3 jog to inter-col lane -> via2(M2 south) or via3(M4 south)
# shared inter-col lanes: west-side lines use M2, east-side use M4 (diff layers)
EM4LANES = {}
for c in range(6):
    ex = EX0 + c * EPX
    EWL = [ex - 16.0 + t * 1.0 for t in range(7)]
    EEL = [ex + 35.0 + t * 1.0 for t in range(7)]
    EM4LANES[c] = (EWL, EEL)
for e in range(42):
    ex, ey = epos(e)
    c = e % 6
    EWL, EEL = EM4LANES[c]
    erow = e // 6
    for n, (pinX, net) in enumerate(((ex + 24.5, f"enp{e}"), (ex + 25.5, f"enn{e}"))):
        _jy = ey + 0.3 + (c % 2) * 0.8
        if n == 1:
            m3v(pinX, min(ey + 0.3, _jy), max(ey + 0.3, _jy), net, w=0.3)
        if n == 0:
            laneX = EWL[erow]
            via("via2", pinX, ey + 0.3, net)
            m3h(_jy, min(pinX, laneX), max(pinX, laneX), net, w=0.3)
            via("via2", laneX, _jy, net)
            m2v(laneX, 8.0, ey + 0.3, net)
        else:
            laneX = EEL[erow]
            via("via2", pinX, ey + 0.3, net)
            m3h(_jy, min(pinX, laneX), max(pinX, laneX), net, w=0.3)
            via("via3", laneX, _jy, net)
            m4v(laneX, 8.0, ey + 0.3, net)
    # vk -> vss via1 to rail below
    via("via1", ex + 12.0, ey + 0.6, "vss")


# dummy chains (degree-8 equalization)
# Dummy pins (M4 rails p/n) tap into the net's own lane vertical (same net):
# M4 stub over pin rail, M3 jog at a macro-free y to a private corridor x,
# M4 up/down to an EXISTING street TY of the net, M3 to the lane, via.
# No new TYs, no shared columns, no bank streets.
def _pin_of(i: int, rail: int) -> float:
    _ox, _oy = opos(i)
    return _ox + (0.77 if rail == 0 else 44.4)


for (i, rail, laneX, slotY), slots in sorted(
    DUMGROUPS.items(), key=lambda kv: (kv[0][0] // 4, kv[0][1], _pin_of(kv[0][0], kv[0][1]))
):
    ox, oy = opos(i)
    L = lanes(i)
    net = nip(i) if rail == 0 else nin(i)
    pinX = laneX + (0.8 if rail == 0 else 1.85)
    ys = [dy + 0.3 for (dx, dy) in slots]
    ytop, ybot = max(ys), min(ys)
    # join street: nearest street that already has a TY for this net
    cands = [s for s in ("SMS", "S01", "S12", "S23", "NMS") if net in street_tracks.get(s, {})]
    assert cands, f"no TY for {net}"
    stD = min(cands, key=lambda s: abs((STREETS[s][0] + STREETS[s][1]) / 2 - (ytop + ybot) / 2))
    tyD = street_tracks[stD][net]
    Lx = (ox - 3.0) if rail == 0 else L["in"]
    if slotY > 500.0:
        # north (y~580): M4 down from pin rail to NMS TY, M3 to lane, via.
        # NMS forced (above oscs); pinX avoids lanes via slot filter.
        stD = "NMS"
        tyD = street_tracks["NMS"][net] if net in street_tracks.get("NMS", {}) else alloc_TY("NMS", net)
        m4v(pinX, tyD, ytop + 1.0, net)
        via("via3", pinX, tyD, net)
        m3h(tyD, min(pinX, Lx), max(pinX, Lx), net)
        via("via3", Lx, tyD, net)
    elif ytop < 160.0:
        # south (y~66): M4 up from pin rail to SMS TY, M3 to lane, via.
        # SMS forced (below oscs); pinX avoids trunks/vias via slot filter.
        stD = "SMS"
        tyD = street_tracks["SMS"][net] if net in street_tracks.get("SMS", {}) else alloc_TY("SMS", net)
        m4v(pinX, ybot - 1.0, tyD, net)
        via("via3", pinX, tyD, net)
        m3h(tyD, min(pinX, Lx), max(pinX, Lx), net)
        via("via3", Lx, tyD, net)
    else:
        # east (gap y, clear zone): M4 up/down from pin rail to TY, M3 to
        # lane, via. Clear of macros (east of bank) and FREEX (spacing).
        cands = [s for s in ("SMS", "S01", "S12", "S23", "NMS") if net in street_tracks.get(s, {})]
        assert cands, f"no TY for {net}"
        stD = min(cands, key=lambda s: abs((STREETS[s][0] + STREETS[s][1]) / 2 - (ytop + ybot) / 2))
        tyD = street_tracks[stD][net]
        m4v(pinX, min(ybot, tyD), max(ytop, tyD), net)
        via("via3", pinX, tyD, net)
        m3h(tyD, min(pinX, Lx), max(pinX, Lx), net)
        via("via3", Lx, tyD, net)
# REF dummies: short local stubs (M4 up + via3 + M3 south to pin-rail y,
# M3 east/west along same-net rails into REF pins). No streets/channels.
for dx, dy in REFDSLOTS:
    for rail, net in ((0, REFN["ip"]), (1, REFN["in"])):
        pinX = dx + (0.8 if rail == 0 else 1.85)
        jy = 57.25 if rail == 0 else 58.0
        m4v(pinX, jy, dy + 2.0, net)
        via("via3", pinX, jy, net)
        m3h(jy, min(pinX, 150.77 if rail == 0 else 194.4), max(pinX, 150.77 if rail == 0 else 194.4), net, w=0.3)


# power
# M1 vss/vdd row rails + buses (vss rails stop before edge bank)
for i in range(16):
    ox, oy = opos(i)
    if i % 4 == 0:
        m1h(oy + 0.6, -12.0, 480.0, "vss")
        m1h(oy + 15.3, 60.0, 426.0, "vdd")
m2v(60.0, 0.0, 900.0, "vss", w=0.4)
m1v(938.0, 0.0, 900.0, "vss", w=4.0)
for _ii in range(16):
    if _ii % 4 == 0:
        via("via1", 60.0, opos(_ii)[1] + 0.6, "vss")
via("via1", 60.0, 66.6, "vss")
via("via1", 60.0, 40.6, "vss")
via("via1", 60.0, 24.6, "vss")
for e in range(0, 42, 6):
    ex, ey = epos(e)
    m1h(ey + 0.6, 640.0, 952.0, "vss")
# south band vss/vdd rails
m1h(66.6, -12.0, 480.0, "vss")
m1h(40.6, 70.0, 208.0, "vss")
m1h(24.6, 150.0, 760.0, "vss")
m1h(36.9 + 0.4, 150.0, 760.0, "vdd")
m1h(55.3, 140.0, 210.0, "vdd")
# west/east dummy vss stubs
for dx, dy in DUMPOS.values():
    if dx < 100.0:
        m1h(dy + 0.6, dx, 72.0, "vss")
    elif dx > 800.0:
        m1h(dy + 0.6, dx, 938.0, "vss")
# vdd M5 straps + ring
for gx in (157.0, 253.0, 370.0):
    paint_rect("metal5", gx - 2.5, -2.0, gx + 2.5, 468.0, "vdd")
    paint_rect("metal5", gx - 2.5, 740.0, gx + 2.5, 902.0, "vdd")
paint_rect("metal5", -7.0, -7.0, -2.0, 902.0, "vdd")
paint_rect("metal5", 937.0, -7.0, 942.0, 902.0, "vdd")
paint_rect("metal5", -7.0, -7.0, 942.0, -2.0, "vdd")
paint_rect("metal5", -7.0, 897.0, 942.0, 902.0, "vdd")
# vss M5 ring (bottom split at vdd guard bridge x -8..-4)
paint_rect("metal5", -15.0, -15.0, -10.0, 910.0, "vss")
paint_rect("metal5", 945.0, -15.0, 950.0, 910.0, "vss")
paint_rect("metal5", -15.0, -15.0, -8.0, -10.0, "vss")
paint_rect("metal5", -4.0, -15.0, 950.0, -10.0, "vss")
paint_rect("metal5", -15.0, 905.0, 950.0, 910.0, "vss")
# vdd via stacks (M1 rail -> M5 strap) in gap lanes
for i in range(0, 16, 4):
    ox, oy = opos(i)
    for gx in (157.0, 253.0, 370.0):
        via("via1", gx, oy + 15.3, "vdd")
        via("via2", gx, oy + 15.3, "vdd")
        via("via3", gx, oy + 15.3, "vdd")
        via("via4", gx, oy + 15.3, "vdd")
via("via1", 140.0, 55.3, "vdd")
via("via2", 140.0, 55.3, "vdd")
via("via3", 140.0, 55.3, "vdd")
via("via4", 140.0, 55.3, "vdd")
via("via1", 157.0, 37.3, "vdd")
via("via2", 157.0, 37.3, "vdd")
via("via3", 157.0, 37.3, "vdd")
via("via4", 157.0, 37.3, "vdd")
# vss ring tie-downs at corners
for corner_x, corner_y in ((-12.5, -12.5), (947.5, -12.5), (-12.5, 907.5), (947.5, 907.5)):
    via("via1", corner_x, corner_y, "vss")
    via("via2", corner_x, corner_y, "vss")
    via("via3", corner_x, corner_y, "vss")
    via("via4", corner_x, corner_y, "vss")
# dnwell + guard rings
T.append("paint_rect dnwell -2.0 -2.0 942.0 904.0")
T.append("paint_rect nwell -24.0 -24.0 964.0 -17.0")
T.append("paint_rect nwell -24.0 917.0 964.0 924.0")
T.append("paint_rect nwell -24.0 -24.0 -17.0 924.0")
T.append("paint_rect nwell 957.0 -24.0 964.0 924.0")
for yy0, yy1 in ((-22.0, -19.0), (919.0, 922.0)):
    T.append(f"paint_rect nsd -22.0 {yy0} 962.0 {yy1}")
    T.append(f"paint_rect li -22.0 {yy0} 962.0 {yy1}")
    T.append(f"paint_rect metal1 -22.0 {yy0} 962.0 {yy1}")
    _mx = -21.0
    while _mx < 961.0:
        T.append(f"box values {_mx:.3f}um {yy0 + 1.0:.3f}um {_mx + 0.17:.3f}um {yy1 - 1.0:.3f}um")
        T.append("sky130::mcon_draw")
        _mx += 2.0
for xx0, xx1 in ((-22.0, -19.0), (959.0, 962.0)):
    T.append(f"paint_rect nsd {xx0} -22.0 {xx1} 922.0")
    T.append(f"paint_rect li {xx0} -22.0 {xx1} 922.0")
    T.append(f"paint_rect metal1 {xx0} -22.0 {xx1} 922.0")
    _my = -21.0
    while _my < 921.0:
        T.append(f"box values {xx0 + 1.0:.3f}um {_my:.3f}um {xx1 - 1.0:.3f}um {_my + 0.17:.3f}um")
        T.append("sky130::mcon_draw")
        _my += 2.0
reg("metal1", -22.0, -22.0, 962.0, -19.0, "vdd")
# N+ guard M1 east extension to vdd M5 bridge point + stacked via to M5
T.append("paint_rect metal1 -22.0 -21.0 -5.0 -19.0")
T.append("box values -6.8um -21.8um -5.2um -20.2um")
T.append("sky130::via1_draw")
T.append("box values -6.8um -21.8um -5.2um -20.2um")
T.append("paint metal2")
T.append("box values -6.8um -21.8um -5.2um -20.2um")
T.append("sky130::via2_draw")
T.append("box values -6.8um -21.8um -5.2um -20.2um")
T.append("paint metal3")
T.append("box values -6.8um -21.8um -5.2um -20.2um")
T.append("sky130::via3_draw")
T.append("box values -6.8um -21.8um -5.2um -20.2um")
T.append("paint metal4")
T.append("box values -6.8um -21.8um -5.2um -20.2um")
T.append("sky130::via4_draw")
T.append("paint_rect metal5 -6.8 -21.8 -5.2 -5.0")
reg("metal1", -22.0, -21.0, -5.0, -19.0, "vdd")
reg("metal2", -6.8, -21.8, -5.2, -20.2, "vdd")
reg("metal3", -6.8, -21.8, -5.2, -20.2, "vdd")
reg("metal4", -6.8, -21.8, -5.2, -20.2, "vdd")
reg("metal5", -6.8, -21.8, -5.2, -5.0, "vdd")
T.append("paint_rect psd -12.0 -12.0 952.0 -9.0")
T.append("paint_rect li -12.0 -12.0 952.0 -9.0")
T.append("paint_rect metal1 -12.0 -12.0 952.0 -9.0")
T.append("paint_rect psd -12.0 909.0 952.0 912.0")
T.append("paint_rect li -12.0 909.0 952.0 912.0")
T.append("paint_rect metal1 -12.0 909.0 952.0 912.0")
T.append("paint_rect psd -12.0 -12.0 -9.0 912.0")
T.append("paint_rect li -12.0 -12.0 -9.0 912.0")
T.append("paint_rect metal1 -12.0 -12.0 -9.0 912.0")
T.append("paint_rect psd 949.0 -12.0 952.0 912.0")
T.append("paint_rect li 949.0 -12.0 952.0 912.0")
T.append("paint_rect metal1 949.0 -12.0 952.0 912.0")
_mx = -11.0
while _mx < 951.0:
    T.append(f"box values {_mx:.3f}um -11.8um {_mx + 0.17:.3f}um -9.2um")
    T.append("sky130::mcon_draw")
    T.append(f"box values {_mx:.3f}um 909.2um {_mx + 0.17:.3f}um 911.8um")
    T.append("sky130::mcon_draw")
    _mx += 2.0
_my = -11.0
while _my < 911.0:
    T.append(f"box values -11.8um {_my:.3f}um -9.2um {_my + 0.17:.3f}um")
    T.append("sky130::mcon_draw")
    T.append(f"box values 949.2um {_my:.3f}um 951.8um {_my + 0.17:.3f}um")
    T.append("sky130::mcon_draw")
    _my += 2.0
reg("metal1", -12.0, -12.0, 952.0, -9.0, "vss")
reg("metal1", -12.0, 909.0, 952.0, 912.0, "vss")
reg("metal1", -12.0, -12.0, -9.0, 912.0, "vss")
reg("metal1", 949.0, -12.0, 952.0, 912.0, "vss")

# ports
P: list[str] = []


def port(name: str, layer: str, x0: float, y0: float, x1: float, y1: float, net: str | None = None) -> None:
    reg(layer, x0, y0, x1, y1, net if net else name)
    P.append(f"put_port {name} {layer} {x0:.3f} {y0:.3f} {x1:.3f} {y1:.3f} {len(P) + 1}")


for e in range(42):
    _c, _r = e % 6, e // 6
    _lx = EM4LANES[_c][0][_r]
    port(f"enp{e}", "metal2", _lx - 0.3, 8.0, _lx + 0.3, 12.0)
    _lx2 = EM4LANES[_c][1][_r]
    port(f"enn{e}", "metal4", _lx2 - 0.3, 8.0, _lx2 + 0.3, 12.0)
port("rst", "metal5", 99.2, 8.0, 100.8, 12.0)
port("rstb", "metal5", 199.2, 8.0, 200.8, 12.0)
port("vbias", "metal5", 309.2, 8.0, 310.8, 12.0)
port("vref_bias", "metal4", 139.2, 8.0, 139.8, 12.0)
port("shil_clk_in", "metal2", 29.5, 8.0, 30.5, 12.0)
port("vdd", "metal5", 939.0, 8.0, 941.0, 12.0)
port("vss", "metal5", -14.0, 8.0, -11.0, 12.0)
port("ref_ip", "metal4", 29.7, 8.0, 30.3, 12.0)
port("ref_in", "metal4", 31.7, 8.0, 32.3, 12.0)
port("ref_qp", "metal4", 209.2, 8.0, 209.8, 12.0)
port("ref_qn", "metal4", 210.7, 8.0, 211.3, 12.0)
for i in range(16):
    port(f"n{i}_p", "metal4", FREEX[2 * i] - 0.3, 690.0, FREEX[2 * i] + 0.3, 694.0, nqp(i))
    port(f"n{i}_n", "metal4", FREEX[2 * i + 1] - 0.3, 690.0, FREEX[2 * i + 1] + 0.3, 694.0, nqn(i))


# reference LVS netlist (independent topology generator)
def emit_ref(path: Path) -> None:
    R = []
    R.append("* kuramoto_tile4x4_core reference schematic (generated from King's-graph topology)")
    R.append(".subckt mim_delay_cell inp inn outp outn vbias shil_in vdd vss")
    R.append("Xn1 outn inp tail vss sky130_fd_pr__nfet_01v8 w=2.0 l=0.5")
    R.append("Xn2 outp inn tail vss sky130_fd_pr__nfet_01v8 w=2.0 l=0.5")
    R.append("Xpd1 outn outn vdd vdd sky130_fd_pr__pfet_01v8 w=1.6 l=0.5")
    R.append("Xpd2 outp outp vdd vdd sky130_fd_pr__pfet_01v8 w=0.8 l=0.5")
    R.append("Xpx1 outn outp vdd vdd sky130_fd_pr__pfet_01v8 w=0.8 l=0.5")
    R.append("Xpx2 outp outn vdd vdd sky130_fd_pr__pfet_01v8 w=0.8 l=0.5")
    R.append("Xtail tail vbias vss vss sky130_fd_pr__nfet_01v8 w=2.4 l=0.8")
    R.append("Xshilcap shil_in tail sky130_fd_pr__cap_mim_m3_1 w=2 l=6")
    R.append("Xdp_l outn vdd outn vdd sky130_fd_pr__pfet_01v8 w=0.8 l=0.5")
    R.append("Xdp_r outp vdd outp vdd sky130_fd_pr__pfet_01v8 w=0.8 l=0.5")
    R.append("Xdn_l tail vss tail vss sky130_fd_pr__nfet_01v8 w=0.5 l=0.5")
    R.append("Xdn_r tail vss tail vss sky130_fd_pr__nfet_01v8 w=0.5 l=0.5")
    R.append("Xdt_l vss vss vss vss sky130_fd_pr__nfet_01v8 w=0.6 l=0.8")
    R.append("Xdt_r vss vss vss vss sky130_fd_pr__nfet_01v8 w=0.6 l=0.8")
    R.append(".ends mim_delay_cell")
    R.append(".subckt rst_pi2_cell ip in ref_qp ref_qn rst rstb vdd vss")
    R.append("Xrst_np ip rst  ref_qp vss sky130_fd_pr__nfet_01v8 w=2.0 l=0.25")
    R.append("Xrst_pp ip rstb ref_qp vdd sky130_fd_pr__pfet_01v8 w=4.0 l=0.25")
    R.append("Xrst_nn in rst  ref_qn vss sky130_fd_pr__nfet_01v8 w=2.0 l=0.25")
    R.append("Xrst_pn in rstb ref_qn vdd sky130_fd_pr__pfet_01v8 w=4.0 l=0.25")
    R.append(".ends rst_pi2_cell")
    R.append(".subckt mim_ring_osc4 ip in qp qn vbias shil_in ref_qp ref_qn rst rstb vdd vss")
    R.append("Xst1 ip   in   s1p  s1n  vbias shil_in vdd vss mim_delay_cell")
    R.append("Xst2 s1p  s1n  qp   qn   vbias shil_in vdd vss mim_delay_cell")
    R.append("Xst3 qp   qn   s3p  s3n  vbias shil_in vdd vss mim_delay_cell")
    R.append("Xst4 s3p  s3n  in   ip   vbias shil_in vdd vss mim_delay_cell")
    R.append("Xrst ip in ref_qp ref_qn rst rstb vdd vss rst_pi2_cell")
    R.append(".ends mim_ring_osc4")
    R.append(".subckt coupler_gm_1way ip_a in_a ip_b in_b vk_bias vss")
    R.append("Xab1 in_b ip_a tab vss sky130_fd_pr__nfet_01v8 w=0.8 l=0.5")
    R.append("Xab2 ip_b in_a tab vss sky130_fd_pr__nfet_01v8 w=0.8 l=0.5")
    R.append("Xtab tab vk_bias vss vss sky130_fd_pr__nfet_01v8 w=2.4 l=0.8")
    R.append("Xdc_l in_b vss in_b vss sky130_fd_pr__nfet_01v8 w=0.8 l=0.5")
    R.append("Xdc_r ip_b vss ip_b vss sky130_fd_pr__nfet_01v8 w=0.8 l=0.5")
    R.append("Xdt_l vss vss vss vss sky130_fd_pr__nfet_01v8 w=0.6 l=0.8")
    R.append("Xdt_r vss vss vss vss sky130_fd_pr__nfet_01v8 w=0.6 l=0.8")
    R.append(".ends coupler_gm_1way")
    R.append(".subckt tile_edge_cell ap an bp bn en_pos en_neg vk vss")
    R.append("XplusAB ap an bp bn en_pos vss coupler_gm_1way")
    R.append("XplusBA bp bn ap an en_pos vss coupler_gm_1way")
    R.append("XminusAB an ap bp bn en_neg vss coupler_gm_1way")
    R.append("XminusBA bn bp ap an en_neg vss coupler_gm_1way")
    R.append(".ends tile_edge_cell")
    R.append(".subckt dummy_load_cell p n vss")
    R.append("XD0 p n n p vss vss coupler_gm_1way")
    R.append("XD1 n p p n vss vss coupler_gm_1way")
    R.append(".ends dummy_load_cell")
    R.append(".subckt ps_boost in out vdd vss")
    R.append("Xip mid in vdd vdd sky130_fd_pr__pfet_01v8 w=6 l=0.15")
    R.append("Xin mid in vss vss sky130_fd_pr__nfet_01v8 w=3 l=0.15")
    R.append("Xop out mid vdd vdd sky130_fd_pr__pfet_01v8 w=48 l=0.15")
    R.append("Xon out mid vss vss sky130_fd_pr__nfet_01v8 w=24 l=0.15")
    R.append(".ends ps_boost")
    R.append(".subckt ps_quad_buf in out vdd vss")
    R.append("X0 in out vdd vss ps_boost")
    R.append(".ends ps_quad_buf")
    pins = []
    for e in range(42):
        pins.append(f"enp{e}")
    for e in range(42):
        pins.append(f"enn{e}")
    for i in range(16):
        pins.append(f"n{i}_p")
        pins.append(f"n{i}_n")
    pins += ["ref_ip", "ref_in", "ref_qp", "ref_qn", "shil_clk_in", "rst", "rstb", "vbias", "vref_bias", "vdd", "vss"]
    R.append(f".subckt kuramoto_tile4x4_core {' '.join(pins)}")
    for i in range(16):
        R.append(
            f"XR{i} {nip(i)} {nin(i)} {nqp(i)} {nqn(i)} vbias shil_q{QOF[i]} ref_qp ref_qn rst rstb vdd vss mim_ring_osc4"
        )
    R.append("XR_REF ref_ip ref_in ref_qp ref_qn vref_bias vss ref_qp ref_qn rst rstb vdd vss mim_ring_osc4")
    for e, (a, b) in enumerate(EDGES):
        R.append(f"XE{e} {nip(a)} {nin(a)} {nip(b)} {nin(b)} enp{e} enn{e} vss vss tile_edge_cell")
    for i in range(16):
        for k in range(DUM[i]):
            R.append(f"XD{i}_{k} {nip(i)} {nin(i)} vss dummy_load_cell")
    for j in range(8):
        R.append(f"XDR{j} ref_ip ref_in vss dummy_load_cell")
    for q in range(4):
        R.append(f"XQ{q} shil_clk_in shil_q{q} vdd vss ps_quad_buf")
    R.append(".ends kuramoto_tile4x4_core")
    path.write_text("\n".join(R) + "\n")


# main

if __name__ == "__main__":
    errs = check_paint()
    OUT.mkdir(parents=True, exist_ok=True)
    report = OUT / "all_conf.txt"
    report.write_text("".join(e + "\n" for e in errs))
    if errs:
        raise SystemExit(f"{len(errs)} routing conflicts on {len(painted)} painted rectangles. See {report}")
    emit_ref(OUT / "ref_chip4x4_lvs.spice")
    imports = [
        f"gds read ../../layout/{name}.gds"
        for name in ("mim_ring_osc4", "tile_edge_cell", "dummy_load_cell", "ps_quad_buf")
    ]
    (OUT / "import_macros.tcl").write_text("\n".join(imports + ["writeall force", "quit -noprompt"]) + "\n")
    body = H + T + P
    tail = []
    tail.append("save kuramoto_tile4x4_core.mag")
    tail.append("drc style drc(full)")
    tail.append("drc check")
    tail.append("drc catchup")
    tail.append('puts "=== chip4x4 DRC ==="')
    tail.append("drc count total")
    tail.append("select top cell")
    tail.append("foreach {why boxes} [drc listall why] {")
    tail.append('    puts "  CHIP_DRC ([llength $boxes]): $why | sample=[lindex $boxes 0]"')
    tail.append("}")
    tail.append("extract all")
    tail.append("ext2spice lvs")
    tail.append("ext2spice hierarchy off")
    tail.append("ext2spice subcircuit top on")
    tail.append("ext2spice -o kuramoto_tile4x4_core_lvs.spice")
    tail.append("ext2spice hierarchy on")
    tail.append("ext2spice cthresh 0")
    tail.append("ext2spice rthresh 0")
    tail.append("ext2spice -o kuramoto_tile4x4_core_pex.spice")
    tail.append("gds write kuramoto_tile4x4_core.gds")
    tail.append("writeall force")
    tail.append("quit -noprompt")
    (OUT / "build_chip4x4.tcl").write_text("\n".join(body + tail) + "\n")
