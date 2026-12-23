"""Generate quad_tile_2x2 and its reference under .local/layout. Run Magic there."""

from gds_grid_router import EDGE_DEF, NODES, RING_OF, RING_X, TRUNKS, Macro, Router, quad, ring

W = 290.0
r = Router("quad_tile_2x2")
edge = Macro(
    "tile_edge_cell_v2",
    {
        "ap": ("metal4", (0.60, 0.00, 1.00, 0.60)),
        "an": ("metal4", (1.50, 0.00, 1.90, 0.60)),
        "bp": ("metal4", (29.00, 46.40, 29.40, 47.00)),
        "bn": ("metal4", (28.10, 46.40, 28.50, 47.00)),
        "en_pos": ("metal3", (21.33, 0.00, 21.67, 0.60)),
        "en_neg": ("metal3", (22.33, 0.00, 22.67, 0.60)),
        "vk": ("metal3", (20.33, 0.00, 20.67, 0.60)),
        "vss": ("metal1", (0.00, 0.20, 0.80, 1.00)),
    },
)
sgt = Macro(
    "shil_and3_cell",
    {
        "a": ("metal3", (2.80, 0.00, 3.20, 1.00)),
        "b": ("metal3", (6.80, 0.00, 7.20, 1.00)),
        "c": ("metal3", (10.80, 0.00, 11.20, 1.00)),
        "out": ("metal2", (17.20, 5.81, 18.00, 6.09)),
        "vdd": ("metal1", (0.00, 10.90, 0.80, 11.70)),
        "vss": ("metal1", (0.00, 0.20, 0.80, 1.00)),
    },
)

for rn, rx in RING_X.items():
    r.place(ring, rn, rx, 10.0)
EDGE_X = {"E0": 12.0, "E1": 52.0, "E2": 96.0, "E3": 140.0, "E4": 184.0, "E5": 228.0}
for en, ex in EDGE_X.items():
    r.place(edge, en, ex, 62.0)

r.place(sgt, "Xsg", 14.0, 118.0)
r.place(quad, "Xdrv", 42.0, 118.0)
for i, n in enumerate(NODES):
    rn = RING_OF[n]
    pins_p = [(rn, "ip")]
    pins_n = [(rn, "in")]
    for e, a, b in EDGE_DEF:
        if a == n:
            pins_p.append((e, "ap"))
            pins_n.append((e, "an"))
        if b == n:
            pins_p.append((e, "bp"))
            pins_n.append((e, "bn"))
    r.add_net(f"ip{i}", pins_p)
    r.add_net(f"in{i}", pins_n)

r.add_net("shil_quad", [(RING_OF[n], "shil_in") for n in NODES] + [("Xdrv", "out")])
r.add_net("shil_gated", [("Xsg", "out"), ("Xdrv", "in")])
r.add_net("shil_clk", [("Xsg", "a")])
r.add_net("shil_en", [("Xsg", "b")])
r.add_net("q_en", [("Xsg", "c")])
r.add_net("vbias", [(RING_OF[n], "vbias") for n in NODES])
r.add_net("vk", [(e, "vk") for (e, _, _) in EDGE_DEF])
r.add_net("rst", [(RING_OF[n], "rst") for n in NODES])
r.add_net("rstb", [(RING_OF[n], "rstb") for n in NODES])
r.add_net("ref_qp", [(RING_OF[n], "ref_qp") for n in NODES])
r.add_net("ref_qn", [(RING_OF[n], "ref_qn") for n in NODES])
for k, (e, _, _) in enumerate(EDGE_DEF):
    r.add_net(f"enp{k}", [(e, "en_pos")])
    r.add_net(f"enn{k}", [(e, "en_neg")])
r.add_net("vdd", [(RING_OF[n], "vdd") for n in NODES] + [("Xsg", "vdd"), ("Xdrv", "vdd")])
r.add_net(
    "vss",
    [(RING_OF[n], "vss") for n in NODES] + [("Xsg", "vss"), ("Xdrv", "vss")] + [(e, "vss") for (e, _, _) in EDGE_DEF],
)
for i, n in enumerate(NODES):
    r.add_net(f"qp{i}", [(RING_OF[n], "qp")])
    r.add_net(f"qn{i}", [(RING_OF[n], "qn")])

# Power rails and bias
r.add_seg("vss", "metal4", (0.0, 2.0, W, 4.0))
r.add_seg("vdd", "metal4", (0.0, 5.0, W, 7.0))
r.add_seg("vbias", "metal2", (0.0, 8.25, W, 8.75))
r.ports["vss"] = ("metal4", (0.0, 2.0, 2.0, 4.0))
r.ports["vdd"] = ("metal4", (0.0, 5.0, 2.0, 7.0))
r.ports["vbias"] = ("metal2", (0.0, 8.25, 2.0, 8.75))

# West M3 power backbones (full height)
r.add_seg("vss", "metal3", (4.0, 2.0, 6.0, 120.0))
r.columns.append((5.0, 2.0, 120.0, "vss", 1.0))
r.add_seg("vdd", "metal3", (7.0, 2.0, 9.0, 132.0))
r.columns.append((8.0, 2.0, 132.0, "vdd", 1.0))

VSS_ALLOW = r.rail("vss")
VDD_ALLOW = r.rail("vdd")
# M1 power bridges across rows
r.add_seg("vss", "metal1", (4.0, 10.45, 280.0, 10.75), (), VSS_ALLOW)  # ring vss
r.add_seg("vss", "metal1", (4.0, 62.45, 265.0, 62.75), (), VSS_ALLOW)  # edge vss
r.add_seg("vdd", "metal1", (7.0, 25.15, 280.0, 25.45), (), VDD_ALLOW)  # ring vdd

# Row 3 power (Xsg + Xdrv):
# Xsg (bbox y=0.2..12.0 placed at 118 -> cell y=0 at 117.8; vss M1 at 118.0..118.8, vdd M1 at 128.7..129.5)
# Xdrv (bbox y=0.2..14.0 placed at 118 -> cell y=0 at 117.8; vss M1 at 118.0..118.8, vdd M1 at 130.7..131.5)
_, pr_sg_vss = r.pin("Xsg", "vss")
_, pr_dr_vss = r.pin("Xdrv", "vss")
y_r3_vss = (pr_sg_vss[1] + pr_sg_vss[3]) / 2
r.add_seg("vss", "metal1", (4.0, y_r3_vss - 0.15, pr_dr_vss[2], y_r3_vss + 0.15), (pr_sg_vss, pr_dr_vss), VSS_ALLOW)

_, pr_sg_vdd = r.pin("Xsg", "vdd")
_, pr_dr_vdd = r.pin("Xdrv", "vdd")
y_sg_vdd = (pr_sg_vdd[1] + pr_sg_vdd[3]) / 2
y_dr_vdd = (pr_dr_vdd[1] + pr_dr_vdd[3]) / 2
r.add_seg("vdd", "metal1", (7.0, y_sg_vdd - 0.15, pr_sg_vdd[2], y_sg_vdd + 0.15), (pr_sg_vdd,), VDD_ALLOW)
r.add_seg("vdd", "metal1", (7.0, y_dr_vdd - 0.15, pr_dr_vdd[2], y_dr_vdd + 0.15), (pr_dr_vdd,), VDD_ALLOW)

for kind, cx, y in [
    ("vss", 5.0, 10.6),
    ("vss", 5.0, 62.6),
    ("vss", 5.0, y_r3_vss),
    ("vdd", 8.0, 25.3),
    ("vdd", 8.0, y_sg_vdd),
    ("vdd", 8.0, y_dr_vdd),
]:
    r.via(kind, "via1", cx, y)
    r.via(kind, "via2", cx, y)
for kind, cx, y in [("vss", 5.0, 3.0), ("vdd", 8.0, 6.0)]:
    r.via(kind, "via3", cx, y)

# vbias drops
for rn in ("X00", "X10", "X01", "X11"):
    _, pr = r.pin(rn, "vbias")
    pcx = (pr[0] + pr[2]) / 2
    conn = r.connected_pin_metal(rn, "vbias", "metal2")
    r.add_seg("vbias", "metal2", (pcx - 0.25, 8.25, pcx + 0.25, pr[3]), (pr,), conn)


BANDS = {
    "ip0": 31.5,
    "in0": 34.9,
    "ip1": 38.3,
    "in1": 41.7,
    "ip2": 45.1,
    "in2": 48.5,
    "ip3": 51.9,
    "in3": 55.3,
    "shil_quad": 58.7,
}
for net, y in BANDS.items():
    r.add_seg(net, "metal5", (0.0, y - 0.8, W, y + 0.8))
    if net != "shil_quad":
        r.ports[net] = ("metal5", (W - 2.0, y - 0.8, W, y + 0.8))


def route_north_pin(net: str, inst: str, p: str, bandy: float, gapx: float, ystub: float) -> None:
    lay, pr = r.pin(inst, p)
    if lay != "metal4":
        raise ValueError(f"{inst}.{p} is on {lay}")
    pcx = (pr[0] + pr[2]) / 2
    conn = r.connected_pin_metal(inst, p, "metal4")
    r.add_seg(net, "metal4", (min(pr[0], gapx) - 0.1, ystub - 0.25, max(pcx, gapx) + 0.25, ystub + 0.25), (pr,), conn)
    r.via(net, "via3", gapx, ystub)
    r.add_seg(net, "metal3", (gapx - 0.25, ystub - 0.25, gapx + 0.25, ystub + 0.25), (pr,))
    c = r.column(gapx, min(ystub, bandy), max(ystub, bandy), net, allow=(pr,))
    if abs(c - gapx) > 0.01:
        r.add_seg(net, "metal3", (min(c, gapx) - 0.25, ystub - 0.25, max(c, gapx) + 0.25, ystub + 0.25), (pr,))
    r.vertical(net, c, ystub, bandy, (pr,))
    r.stack_up(net, c, bandy, (pr,))


# Ring ip/in to bands
for i, n in enumerate(NODES):
    rn = RING_OF[n]
    ix = RING_X[rn]
    r.route_m3_pin(f"ip{i}", rn, "ip", BANDS[f"ip{i}"], colx=ix - 0.8)
    r.route_m3_pin(f"in{i}", rn, "in", BANDS[f"in{i}"], colx=ix + 59.2, jog_dy0=-0.10, jog_dy1=0.30)


NODE_IDX = {n: i for i, n in enumerate(NODES)}
for e, a, b in EDGE_DEF:
    ia, ib = NODE_IDX[a], NODE_IDX[b]
    ex = EDGE_X[e]
    r.route_m4_pin(f"ip{ia}", e, "ap", BANDS[f"ip{ia}"])
    r.route_m4_pin(f"in{ia}", e, "an", BANDS[f"in{ia}"])

    _, pr_bp = r.pin(e, "bp")
    _, pr_bn = r.pin(e, "bn")
    conn_bn = r.connected_pin_metal(e, "bn", "metal4")
    # bn stub north from 108.7 to 109.8, then east to ex+35.5
    r.add_seg(f"in{ib}", "metal4", (pr_bn[0], pr_bn[1], pr_bn[2], 110.0), (pr_bn,), conn_bn)
    route_north_pin(f"ip{ib}", e, "bp", BANDS[f"ip{ib}"], ex + 34.5, 108.7)
    route_north_pin(f"in{ib}", e, "bn", BANDS[f"in{ib}"], ex + 37.5, 109.75)

# shil_quad: Xdrv.out (M2) + 4 rings shil_in (M4)
r.route_m2_pin("shil_quad", "Xdrv", "out", BANDS["shil_quad"], colx=78.0)
for n in NODES:
    rn = RING_OF[n]
    ix = RING_X[rn]
    r.route_m4_pin("shil_quad", rn, "shil_in", BANDS["shil_quad"], colx=ix + 0.95, via_dx=0.55)


_, pr_sgo = r.pin("Xsg", "out")
_, pr_dri = r.pin("Xdrv", "in")
ysg = (pr_sgo[1] + pr_sgo[3]) / 2
ydr = (pr_dri[1] + pr_dri[3]) / 2
conn_sgo = r.connected_pin_metal("Xsg", "out", "metal2")
conn_dri = r.connected_pin_metal("Xdrv", "in", "metal2")
r.add_seg("shil_gated", "metal2", (pr_sgo[0], ysg - 0.14, 38.0, ysg + 0.14), (pr_sgo,), conn_sgo)
r.add_seg("shil_gated", "metal2", (37.86, min(ysg, ydr) - 0.14, 38.14, max(ysg, ydr) + 0.14), (), ())
r.add_seg("shil_gated", "metal2", (37.86, ydr - 0.14, pr_dri[2], ydr + 0.14), (pr_dri,), conn_dri)


# 3. Controls: shil_clk/shil_en/q_en (M4 west), enp0..enn5 + vk (M2 west), rst/rstb/ref_qp/ref_qn (M1 south)
for net, p, ytr in [("shil_clk", "a", 112.5), ("shil_en", "b", 114.0), ("q_en", "c", 115.5)]:
    lay, pr = r.pin("Xsg", p)
    pcx = (pr[0] + pr[2]) / 2
    pcy = (pr[1] + pr[3]) / 2
    conn = r.connected_pin_metal("Xsg", p, "metal3")
    r.add_seg(net, "metal3", (pcx - 0.25, ytr - 0.25, pcx + 0.25, pcy + 0.25), (pr,), conn)
    r.via(net, "via3", pcx, ytr)
    r.add_seg(net, "metal4", (0.0, ytr - 0.25, pcx + 0.25, ytr + 0.25))
    r.ports[net] = ("metal4", (0.0, ytr - 0.25, 2.0, ytr + 0.25))

# M2 trunks for enp0..enn5 (12 trunks y=32..43) + vk (y=44.5)

EN_Y = {f"{a}{k}": 32.0 + (2 * k + (0 if a == "enp" else 1)) * 1.0 for k in range(6) for a in ("enp", "enn")}
for k in range(6):
    e = EDGE_DEF[k][0]
    for net, pname in [(f"enp{k}", "en_pos"), (f"enn{k}", "en_neg")]:
        lay, pr = r.pin(e, pname)
        assert lay == "metal3", (e, pname, lay)
        pcx = (pr[0] + pr[2]) / 2
        pcy = (pr[1] + pr[3]) / 2
        conn = r.connected_pin_metal(e, pname, "metal3")
        ty = EN_Y[net]
        c = r.column(pcx, ty, pcy + 0.25, net, allow=[pr, *conn])
        if abs(c - pcx) > 0.01:
            r.add_seg(net, "metal3", (min(c, pcx) - 0.25, pcy - 0.25, max(c, pcx) + 0.25, pcy + 0.25), (pr,), conn)
        r.vertical(net, c, ty, pcy + 0.25, [pr, *conn])
        r.via(net, "via2", c, ty)
        r.add_seg(net, "metal2", (0.0, ty - 0.25, c + 0.25, ty + 0.25))
        r.ports[net] = ("metal2", (0.0, ty - 0.25, 2.0, ty + 0.25))


VK_Y = 45.0
max_vk_x = 0.0
for e, _, _ in EDGE_DEF:
    _, pr = r.pin(e, "vk")
    pcx = (pr[0] + pr[2]) / 2
    pcy = (pr[1] + pr[3]) / 2
    conn = r.connected_pin_metal(e, "vk", "metal3")
    c = r.column(pcx, VK_Y, pcy + 0.25, "vk", allow=[pr, *conn])
    if abs(c - pcx) > 0.01:
        r.add_seg("vk", "metal3", (min(c, pcx) - 0.25, pcy - 0.25, max(c, pcx) + 0.25, pcy + 0.25), (pr,), conn)
    r.vertical("vk", c, VK_Y, pcy + 0.25, [pr, *conn])
    r.via("vk", "via2", c, VK_Y)
    max_vk_x = max(max_vk_x, c)
r.add_seg("vk", "metal2", (0.0, VK_Y - 0.25, max_vk_x + 0.25, VK_Y + 0.25))
r.ports["vk"] = ("metal2", (0.0, VK_Y - 0.25, 2.0, VK_Y + 0.25))

# South M1 control trunks (rst, rstb, ref_qp, ref_qn)
for _n, _y in TRUNKS.items():
    r.add_seg(_n, "metal1", (0.0, _y - 0.15, W, _y + 0.15))
    r.ports[_n] = ("metal1", (0.0, _y - 0.15, 2.0, _y + 0.15))


r.route_controls()

for i, rn in enumerate(RING_OF.values()):
    r.route_monitor(f"qp{i}", rn, "qp")
    r.route_monitor(f"qn{i}", rn, "qn")
PIN_ORDER = (
    ["vdd", "vss", "vbias", "vk", "shil_clk", "shil_en", "q_en", "rst", "rstb", "ref_qp", "ref_qn"]
    + [f"{a}{k}" for k in range(6) for a in ("enp", "enn")]
    + [f"{a}{i}" for i in range(4) for a in ("ip", "in")]
    + [f"{a}{i}" for i in range(4) for a in ("qp", "qn")]
)

COMMANDS = """save quad_tile_2x2.mag
gds write quad_tile_2x2.gds
select top cell
expand
drc style drc(full)
drc euclidean on
drc on
drc catchup
puts "MAGIC_DRC_QUAD: [drc list count total]"
foreach {why boxes} [drc listall why] {
  puts "  QUAD_DRC ([llength $boxes]): $why | [lindex $boxes 0]"
}
extract do local
extract no all
extract all
antennacheck
ext2spice lvs
ext2spice -o quad_tile_2x2_hier_lvs.spice
flatten quad_flat
load quad_flat
select top cell
extract do local
extract no all
extract all
ext2spice lvs
ext2spice -o quad_tile_2x2_flat_lvs.spice
quit -noprompt"""

if __name__ == "__main__":
    r.write(PIN_ORDER, COMMANDS)
    r.reference(PIN_ORDER, list(r.instances), ["mim_ring_lvs", "tile_edge_v2_lvs", "glue"])
