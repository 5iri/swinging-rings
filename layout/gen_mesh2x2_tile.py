#!/usr/bin/env python3
"""Generate build_mesh2x2.tcl (v0.2 cells verbatim + mesh2x2_local tile) and ref LVS.
Fixes: 5 ports (single vbias), skip M3 VK stub for oy=10/30 (M4 jog instead),
jog-x interval coloring with bias-via/M4-jog restrictions, segmented VDD + M2 bridges.
"""

import json
from pathlib import Path

BASE = Path(__file__).resolve().parent
OUT = BASE.parent / ".local" / "layout"

Point = tuple[float, float]
Wire = tuple[str, str, Point, Point]
plan = json.loads((BASE / "tile_plan8.json").read_text())
ASSIGN: dict[str, tuple[str, str, int, bool]] = {en: (s, d, oy, mir) for en, s, d, oy, mir in plan["assign"]}
LP, RP = 47.6, 56.4
Y0P, Y0N = 12.6, 13.5
RINGS = {"X00": ("L", 0), "X10": ("R", 0), "X01": ("L", 20), "X11": ("R", 20)}
ROX = {"X00": 0, "X10": 56, "X01": 0, "X11": 56}
PIN_DY = {"ipa": 6.875, "ina": 9.2, "ipb": 7.6, "inb": 8.4}
PINX = {False: 48.25, True: 55.75}
CX = 48  # MUST be int (float CX breaks "${CX}.0um" -> "48.0.0um" malformed)
CBBOX_DY = 0.2  # coupler cell bbox min y; getcell lands bbox-min at box -> box y = oy+0.2


def port_xy(ring: str, which: str) -> Point:
    side, oy = RINGS[ring]
    base = Y0P if which == "p" else Y0N
    return ((LP if side == "L" else RP), oy + base)


wires: list[Wire] = []
for en, (s, d, oy, mir) in ASSIGN.items():
    px = PINX[mir]
    wires.append((en, s + "p", port_xy(s, "p"), (px, oy + PIN_DY["ipa"])))
    wires.append((en, s + "n", port_xy(s, "n"), (px, oy + PIN_DY["ina"])))
    wires.append((en, d + "p", port_xy(d, "p"), (px, oy + PIN_DY["ipb"])))
    wires.append((en, d + "n", port_xy(d, "n"), (px, oy + PIN_DY["inb"])))
NET = {
    "X00p": "n00_p",
    "X00n": "n00_n",
    "X01p": "n01_p",
    "X01n": "n01_n",
    "X10p": "n10_p",
    "X10n": "n10_n",
    "X11p": "n11_p",
    "X11n": "n11_n",
}
POOL_L = [49.4, 50.2, 51.0, 51.8]  # left-col nets (n00/n01, ports at 47.6)
POOL_R = [52.6, 53.4, 54.2, 55.0]  # right-col nets (n10/n11, ports at 56.4); L-R edge gap 0.4


def span_of(w: Wire) -> Point:
    return (min(w[2][1], w[3][1]), max(w[2][1], w[3][1]))


order = sorted(range(len(wires)), key=lambda i: span_of(wires[i]))
color_of: dict[int, float] = {}
for ii, i in enumerate(order):
    net, a = wires[i][1:3]
    ylo, yhi = span_of(wires[i])
    pool = POOL_L if a[0] == LP else POOL_R
    used = set()
    same = set()
    for j in order[:ii]:
        if wires[j][1] == net:
            same.add(color_of[j])
        else:
            lo, hi = span_of(wires[j])
            if yhi + 0.6 > lo and hi + 0.6 > ylo:
                used.add(color_of[j])
    available = (same or set(pool)) - used
    if not available:
        raise ValueError(f"No free track for {wires[i]}")
    color_of[i] = min(available)

OUT.mkdir(parents=True, exist_ok=True)
routes = [(en, NET[net], a, b, color_of[i]) for i, (en, net, a, b) in enumerate(wires)]
(OUT / "tile_wires.json").write_text(json.dumps({"wires": routes}, indent=1))

src = (BASE / "build_kuramoto_xor_chip.tcl").read_text()
cells = src.split("# CELL 4:")[0]

T = [cells]
T.append("# --- v0.3 tile adaptation: trim coupler VK M2 bus ends (break M2 abut-shorts ---")
T.append("# --- to ring M2 vbias bars at x=48 / x=56 for oy=0,20). Gates unaffected. ---")
T.append("load coupler_gm_1way")
T.append("box values 0.00um 1.465um 0.40um 1.785um")
T.append("erase metal2")
T.append("box values 7.60um 1.465um 8.00um 1.785um")
T.append("erase metal2")
T.append("save coupler_gm_1way.mag")
T.append("drc style drc(full)")
T.append("drc check")
T.append("drc catchup")
T.append('puts "=== coupler_gm_1way (trimmed) DRC ==="')
T.append("drc count total")
T.append("select top cell")
T.append("foreach {why boxes} [drc listall why] {")
T.append('    puts "  CPLTRIM_DRC ([llength $boxes]): $why | sample=[lindex $boxes 0]"')
T.append("}")
T.append("")
T.append("# ============================================================================")
T.append("# CELL 4: mesh2x2_local — TRUE ZERO-CENTRAL-BUS 2x2 (4-ring, 6-edge) Lego tile")
T.append("# ============================================================================")
T.append("cellname create mesh2x2_local")
T.append("load mesh2x2_local")
T.append("")
T.append("# --- 4 rings: left column normal, right column mirrored (sideways) ---")
for r in ["X00", "X10", "X01", "X11"]:
    side, oy = RINGS[r]
    ox = ROX[r]
    T.append(f"box values {ox}.0um {oy}.0um {ox}.0um {oy}.0um")
    T.append("getcell diff_ring_osc4_core")
    T.append(f"identify {r}")
    if side == "R":
        T.append(f"select cell {r}")
        T.append("sideways  ;# mirror in place (bbox preserved, no move needed)")
        T.append("select clear")
T.append("")
T.append("# --- 6 couplers (box y = oy+0.2 compensates cell bbox-min) ---")
for en, (_s, _d, oy, mir) in ASSIGN.items():
    by = round(oy + CBBOX_DY, 1)
    T.append(f"box values {CX}.0um {by}um {CX}.0um {by}um")
    T.append("getcell coupler_gm_1way")
    T.append(f"identify {en}")
    if mir:
        T.append(f"select cell {en}")
        T.append("sideways  ;# mirror in place")
        T.append("select clear")
T.append("")
T.append("# --- signal routing: M3 horizontals + M4 verticals + via3 + via2 ---")
T.append("proc route_wire {x_port y_port x_pin y_pin x_jog} {")
T.append("    set w 0.30")
T.append(
    "    paint_rect metal3 [expr {min($x_port,$x_jog)}] [expr {$y_port-$w/2}] [expr {max($x_port,$x_jog)}] [expr {$y_port+$w/2}]"
)
T.append(
    "    paint_rect metal4 [expr {$x_jog-0.20}] [expr {min($y_port,$y_pin)}] [expr {$x_jog+0.20}] [expr {max($y_port,$y_pin)}]"
)
T.append(
    "    paint_rect metal3 [expr {min($x_jog,$x_pin)}] [expr {$y_pin-$w/2}] [expr {max($x_jog,$x_pin)}] [expr {$y_pin+$w/2}]"
)
T.append("    foreach vy [list $y_port $y_pin] {")
T.append("        box values [expr {$x_jog-0.20}]um [expr {$vy-0.20}]um [expr {$x_jog+0.20}]um [expr {$vy+0.20}]um")
T.append("        paint metal3")
T.append("        paint metal4")
T.append("        box values [expr {$x_jog-0.17}]um [expr {$vy-0.17}]um [expr {$x_jog+0.17}]um [expr {$vy+0.17}]um")
T.append("        sky130::via3_draw")
T.append("    }")
T.append("    put_via2 $x_pin $y_pin")
T.append("}")
for i, (en, net, a, b) in enumerate(wires):
    jx = color_of[i]
    T.append(f"route_wire {a[0]:.2f} {a[1]:.3f} {b[0]:.2f} {b[1]:.3f} {jx:.1f}  ;# {en} {NET[net]}")
T.append("")
T.append("# --- M1 power bars: VDD segmented (coupler-tail clearance), VSS continuous ---")
for y0, y1 in [(14.90, 15.70), (34.90, 35.70)]:
    T.append(f"paint_rect metal1 0.00 {y0} 48.00 {y1}")
    T.append(f"paint_rect metal1 56.00 {y0} 104.00 {y1}")
for y0, y1 in [(0.20, 1.00), (20.20, 21.00)]:
    T.append(f"paint_rect metal1 0.00 {y0} 104.00 {y1}")
T.append("# M2 VDD bridges across gap")
for yb in [14.95, 34.95]:
    T.append(f"paint_rect metal2 46.00 {yb - 0.15} 58.00 {yb + 0.15}")
    for sx in [47.0, 57.0]:
        T.append(f"box values {sx - 0.14}um {yb - 0.14}um {sx + 0.14}um {yb + 0.14}um")
        T.append("sky130::via1_draw")
T.append("")
T.append("# --- M4 outer power spines ---")
T.append("proc m4spine {x0 x1} { paint_rect metal4 $x0 -14.00 $x1 52.00 }")
for x0, x1 in [(-11, -10), (-9, -8), (-7, -6), (-5, -4), (-3, -2)]:
    T.append(f"m4spine {x0} {x1}")
for x0, x1 in [(107, 108), (109, 110), (111, 112), (113, 114), (115, 116)]:
    T.append(f"m4spine {x0} {x1}")
T.append("# --- M3 jumpers tying left+right M4 spines (vbias/vshil/vk) ---")
for y0, y1, vxl, vxr in [(49.90, 50.20, -6.5, 111.5), (50.70, 51.00, -4.5, 113.5), (51.50, 51.80, -2.5, 115.5)]:
    T.append(f"paint_rect metal3 -7.00 {y0} 116.00 {y1}")
    for vx in [vxl, vxr]:
        ym = round((y0 + y1) / 2, 3)
        T.append(f"box values {vx - 0.27}um {ym - 0.27}um {vx + 0.27}um {ym + 0.27}um")
        T.append("paint metal3")
        T.append("paint metal4")
        T.append(f"box values {vx - 0.17}um {ym - 0.17}um {vx + 0.17}um {ym + 0.17}um")
        T.append("sky130::via3_draw")
T.append("paint_rect metal1 -11.00 0.20 0.00 1.00")
T.append("paint_rect metal1 -9.00 14.90 0.00 15.70")
T.append("paint_rect metal1 -11.00 20.20 0.00 21.00")
T.append("paint_rect metal1 -9.00 34.90 0.00 35.70")
T.append("paint_rect metal1 104.00 0.20 108.00 1.00")
T.append("paint_rect metal1 104.00 14.90 110.00 15.70")
T.append("paint_rect metal1 104.00 20.20 108.00 21.00")
T.append("paint_rect metal1 104.00 34.90 110.00 35.70")
T.append("proc power_stack {sx sy} {")
T.append("    box values [expr {$sx-0.14}]um [expr {$sy-0.14}]um [expr {$sx+0.14}]um [expr {$sy+0.14}]um")
T.append("    sky130::via1_draw")
T.append("    box values [expr {$sx-0.30}]um [expr {$sy-0.30}]um [expr {$sx+0.30}]um [expr {$sy+0.30}]um")
T.append("    paint metal2")
T.append("    box values [expr {$sx-0.14}]um [expr {$sy-0.14}]um [expr {$sx+0.14}]um [expr {$sy+0.14}]um")
T.append("    sky130::via2_draw")
T.append("    box values [expr {$sx-0.30}]um [expr {$sy-0.30}]um [expr {$sx+0.30}]um [expr {$sy+0.30}]um")
T.append("    paint metal3")
T.append("    box values [expr {$sx-0.17}]um [expr {$sy-0.17}]um [expr {$sx+0.17}]um [expr {$sy+0.17}]um")
T.append("    sky130::via3_draw")
T.append("}")
for sx, sy in [
    (-10.5, 0.6),
    (-8.5, 15.3),
    (-10.5, 20.6),
    (-8.5, 35.3),
    (107.5, 0.6),
    (109.5, 15.3),
    (107.5, 20.6),
    (109.5, 35.3),
]:
    T.append(f"power_stack {sx} {sy}")
T.append("paint_rect metal4 -11.00 0.45 -10.20 0.75")
T.append("paint_rect metal4 -9.00 15.15 -8.20 15.45")
T.append("paint_rect metal4 -11.00 20.45 -10.20 20.75")
T.append("paint_rect metal4 -9.00 35.15 -8.20 35.45")
T.append("paint_rect metal4 107.20 0.45 108.00 0.75")
T.append("paint_rect metal4 109.20 15.15 110.00 15.45")
T.append("paint_rect metal4 107.20 20.45 108.00 20.75")
T.append("paint_rect metal4 109.20 35.15 110.00 35.45")
T.append("")
T.append("# --- ring bias stubs (M3, no ring crossing) + via3 to M4 spines ---")
for oy in [0, 20]:
    for dy, vx in [(1.625, -6.5), (2.425, -4.5)]:
        y = round(oy + dy, 3)
        T.append(f"paint_rect metal3 -6.50 {y - 0.15} 0.40 {y + 0.15}")
        T.append(f"put_via2 0.20 {y}")
        T.append(f"box values {vx - 0.27}um {y - 0.27}um {vx + 0.27}um {y + 0.27}um")
        T.append("paint metal3")
        T.append("paint metal4")
        T.append(f"box values {vx - 0.17}um {y - 0.17}um {vx + 0.17}um {y + 0.17}um")
        T.append("sky130::via3_draw")
    for dy, vx in [(1.625, 111.5), (2.425, 113.5)]:
        y = round(oy + dy, 3)
        T.append(f"paint_rect metal3 103.60 {y - 0.15} 114.00 {y + 0.15}")
        T.append(f"put_via2 103.60 {y}")
        T.append(f"box values {vx - 0.27}um {y - 0.27}um {vx + 0.27}um {y + 0.27}um")
        T.append("paint metal3")
        T.append("paint metal4")
        T.append(f"box values {vx - 0.17}um {y - 0.17}um {vx + 0.17}um {y + 0.17}um")
        T.append("sky130::via3_draw")
T.append("")
T.append("# --- coupler VSS stubs (M3 west) + VK stubs (M3 west, x>=0.9 clear of vbias) ---")
T.append("# VK spine feed: via3 at x=2 + M4 jog (-2.5..2) to VK spine.")
T.append("# oy=10,30 VK bus feed uses M4 jog below (ring M3 @rel 11.4 blocks M3).")
for en, (_s, _d, oy, _mir) in ASSIGN.items():
    yvss, yvk = round(oy + 0.6, 3), round(oy + 1.625, 3)
    if oy not in (10, 30):
        T.append(f"paint_rect metal3 -10.50 {yvss - 0.15} 48.60 {yvss + 0.15}  ;# {en} VSS")
        T.append(f"paint_rect metal2 48.10 {yvss - 0.15} 48.50 {yvss + 0.15}")
        T.append(f"put_via1 48.30 {yvss}")
        T.append(f"put_via2 48.30 {yvss}")
        T.append(f"box values -10.77um {yvss - 0.27}um -10.23um {yvss + 0.27}um")
        T.append("paint metal3")
        T.append("paint metal4")
        T.append(f"box values -10.67um {yvss - 0.17}um -10.33um {yvss + 0.17}um")
        T.append("sky130::via3_draw")
    else:
        # M1 VSS bridge in gap (x 48.2..48.8) to nearest VSS bar; avoids ring M3 verticals
        ybar = 1.00 if oy == 10 else 21.00
        T.append(f"paint_rect metal1 48.20 {ybar} 48.80 {yvss + 0.40}  ;# {en} VSS bridge")
    xe = 10.00 if oy in (10, 30) else 48.60
    T.append(f"paint_rect metal3 1.10 {yvk - 0.15} {xe:.2f} {yvk + 0.15}  ;# {en} VK west")
    if oy not in (10, 30):
        T.append(f"put_via2 48.50 {yvk}")
    T.append(f"box values 1.73um {yvk - 0.27}um 2.27um {yvk + 0.27}um")
    T.append("paint metal3")
    T.append("paint metal4")
    T.append(f"box values 1.83um {yvk - 0.17}um 2.17um {yvk + 0.17}um")
    T.append("sky130::via3_draw")
    T.append(f"paint_rect metal4 -2.50 {yvk - 0.15} 2.00 {yvk + 0.15}")
T.append("")
T.append("# --- M4 jogs for oy=10,30 VK bus (west piece -> via3(10) -> vert -> horiz@yj -> drop) ---")
for en, (_s, _d, oy, _mir) in ASSIGN.items():
    if oy not in (10, 30):
        continue
    yvk = round(oy + 1.625, 3)
    yj = round(oy + 14.3, 3)
    T.append(f"box values 9.73um {yvk - 0.27}um 10.27um {yvk + 0.27}um  ;# {en} VK via3(10)")
    T.append("paint metal3")
    T.append("paint metal4")
    T.append(f"box values 9.83um {yvk - 0.17}um 10.17um {yvk + 0.17}um")
    T.append("sky130::via3_draw")
    T.append(f"paint_rect metal4 9.80 {min(yvk, yj)} 10.20 {max(yvk, yj) + 0.20}")
    T.append(f"paint_rect metal4 9.80 {yj - 0.20} 48.00 {yj + 0.20}")
    T.append(f"paint_rect metal4 47.65 {min(yvk, yj)} 47.95 {max(yvk, yj) + 0.20}")
    T.append(f"box values 47.60um {yvk - 0.20}um 48.00um {yvk + 0.20}um")
    T.append("paint metal3")
    T.append("paint metal4")
    T.append(f"box values 47.63um {yvk - 0.17}um 47.97um {yvk + 0.17}um")
    T.append("sky130::via3_draw")
    T.append(f"box values 47.60um {yvk - 0.20}um 48.70um {yvk + 0.20}um")
    T.append("paint metal3")
    T.append(f"put_via2 48.50 {yvk}")
T.append("")
T.append("# --- top-level ports (5) ---")
T.append("put_port vdd   metal4  -9.00 -14.00  -8.00 -13.00  1")
T.append("put_port vss   metal4 -11.00 -14.00 -10.00 -13.00  2")
T.append("put_port vbias metal4  -7.00 -14.00  -6.00 -13.00  3")
T.append("put_port vshil metal4  -5.00 -14.00  -4.00 -13.00  4")
T.append("put_port vk    metal4  -3.00 -14.00  -2.00 -13.00  5")
T.append("")
T.append("save mesh2x2_local.mag")
T.append("drc style drc(full)")
T.append("drc check")
T.append("drc catchup")
T.append('puts "=== mesh2x2_local DRC ==="')
T.append("drc count total")
T.append("select top cell")
T.append("foreach {why boxes} [drc listall why] {")
T.append('    puts "  MESH_DRC ([llength $boxes]): $why | sample=[lindex $boxes 0]"')
T.append("}")
T.append("extract all")
T.append("ext2spice lvs")
T.append("ext2spice hierarchy off")
T.append("ext2spice subcircuit top on")
T.append("ext2spice -o mesh2x2_local_lvs.spice")
T.append("ext2spice hierarchy on")
T.append("ext2spice cthresh 0")
T.append("ext2spice rthresh 0")
T.append("ext2spice -o mesh2x2_local_pex.spice")
T.append("gds write mesh2x2_local.gds")
T.append("writeall force")
T.append("quit -noprompt")

(OUT / "build_mesh2x2.tcl").write_text("\n".join(T) + "\n")
print("wrote build_mesh2x2.tcl")

R = []
R.append("* mesh2x2_local reference (4 rings + 6 1-way couplers, directed cycle+2diag)")
R.append(".subckt diff_delay_cell inp inn outp outn vbias vshil vdd vss")
for line in (BASE / "ref_xor_chip_lvs.spice").read_text().splitlines()[3:21]:
    R.append(line)
R.append(".subckt diff_ring_osc4_core ip in qp qn vbias vshil vdd vss")
R.append("Xst1 ip   in   s1p  s1n  vbias vshil vdd vss diff_delay_cell")
R.append("Xst2 s1p  s1n  qp   qn   vbias vshil vdd vss diff_delay_cell")
R.append("Xst3 qp   qn   s3p  s3n  vbias vshil vdd vss diff_delay_cell")
R.append("Xst4 s3p  s3n  in   ip   vbias vshil vdd vss diff_delay_cell")
R.append(".ends diff_ring_osc4_core")
R.append(".subckt coupler_gm_1way ip_a in_a ip_b in_b vk_bias vss")
R.append("Xab1 in_b ip_a tab vss sky130_fd_pr__nfet_01v8 w=0.8 l=0.5")
R.append("Xab2 ip_b in_a tab vss sky130_fd_pr__nfet_01v8 w=0.8 l=0.5")
R.append("Xtab tab vk_bias vss vss sky130_fd_pr__nfet_01v8 w=2.4 l=0.8")
R.append("Xdc_l in_b vss in_b vss sky130_fd_pr__nfet_01v8 w=0.8 l=0.5")
R.append("Xdc_r ip_b vss ip_b vss sky130_fd_pr__nfet_01v8 w=0.8 l=0.5")
R.append("Xdt_l vss vss vss vss sky130_fd_pr__nfet_01v8 w=0.6 l=0.8")
R.append("Xdt_r vss vss vss vss sky130_fd_pr__nfet_01v8 w=0.6 l=0.8")
R.append(".ends coupler_gm_1way")
R.append(".subckt mesh2x2_local vdd vss vbias vshil vk")
R.append("X00 n00_p n00_n n00_qp n00_qn vbias vshil vdd vss diff_ring_osc4_core")
R.append("X10 n10_p n10_n n10_qp n10_qn vbias vshil vdd vss diff_ring_osc4_core")
R.append("X01 n01_p n01_n n01_qp n01_qn vbias vshil vdd vss diff_ring_osc4_core")
R.append("X11 n11_p n11_n n11_qp n11_qn vbias vshil vdd vss diff_ring_osc4_core")
for en, (s, d, _oy, _mir) in ASSIGN.items():
    sn = {"X00": "n00", "X10": "n10", "X01": "n01", "X11": "n11"}
    xn = {"E0": "Xc0", "E1": "Xc1", "E2": "Xc2", "E3": "Xc3", "E4": "Xc4", "E5": "Xc5"}[en]
    R.append(f"{xn} {sn[s]}_p {sn[s]}_n {sn[d]}_p {sn[d]}_n vk vss coupler_gm_1way")
R.append(".ends mesh2x2_local")
(OUT / "ref_mesh2x2_lvs.spice").write_text("\n".join(R) + "\n")
print("wrote ref_mesh2x2_lvs.spice")
