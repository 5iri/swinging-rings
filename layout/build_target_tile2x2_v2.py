"""Generate target_tile2x2_v2 and its reference under .local/layout. Run Magic there."""

from gds_grid_router import EDGE_DEF, NODES, RING_OF, RING_X, TRUNKS, Macro, Router, quad, ring

W = 290.0
r = Router("target_tile2x2_v2")
tile = Macro(
    "tile_edge_cell",
    {
        "ap": ("metal4", (0.60, 0.00, 1.00, 0.60)),
        "an": ("metal4", (1.50, 0.00, 1.90, 0.60)),
        "bp": ("metal4", (26.00, 44.34, 28.00, 44.66)),
        "bn": ("metal4", (26.80, 43.34, 28.00, 43.66)),
        "en_pos": ("metal2", (24.34, 0.00, 24.66, 0.60)),
        "en_neg": ("metal2", (25.34, 0.00, 25.66, 0.60)),
        "vk": ("metal2", (11.84, 0.00, 12.16, 0.60)),
        "vss": ("metal1", (0.00, 0.20, 0.80, 1.00)),
    },
)
dummy = Macro(
    "dummy_load_cell",
    {
        "p": ("metal4", (0.60, 0.00, 1.00, 0.60)),
        "n": ("metal4", (1.50, 0.00, 2.05, 0.60)),
        "vss": ("metal1", (0.00, 0.20, 0.80, 1.00)),
    },
)

for rn, rx in RING_X.items():
    r.place(ring, rn, rx, 10.0)
r.place(tile, "E0", 10, 60)
r.place(dummy, "D00", 44, 60)
r.place(tile, "E1", 62, 60)
r.place(dummy, "D10", 94, 60)
r.place(tile, "E2", 112, 60)
r.place(dummy, "D01", 144, 60)
r.place(tile, "E3", 162, 60)
r.place(dummy, "D11", 194, 60)
r.place(tile, "E4", 212, 60)
r.place(tile, "E5", 252, 60)
r.place(quad, "Xdrv", 10, 112)
DUM_OF = {"N00": "D00", "N10": "D10", "N01": "D01", "N11": "D11"}

for n in NODES:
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
    pins_p.append((DUM_OF[n], "p"))
    pins_n.append((DUM_OF[n], "n"))
    r.add_net(n + "_p", pins_p)
    r.add_net(n + "_n", pins_n)

r.add_net("shil_quad", [(RING_OF[n], "shil_in") for n in NODES] + [("Xdrv", "out")])
r.add_net("vbias", [(RING_OF[n], "vbias") for n in NODES])
r.add_net("rst", [(RING_OF[n], "rst") for n in NODES])
r.add_net("rstb", [(RING_OF[n], "rstb") for n in NODES])
r.add_net("ref_qp", [(RING_OF[n], "ref_qp") for n in NODES])
r.add_net("ref_qn", [(RING_OF[n], "ref_qn") for n in NODES])
for k, (e, _, _) in enumerate(EDGE_DEF):
    r.add_net(f"enp{k}", [(e, "en_pos")])
    r.add_net(f"enn{k}", [(e, "en_neg")])
r.add_net("vdd", [(RING_OF[n], "vdd") for n in NODES] + [("Xdrv", "vdd")])
vss_pins = (
    [(RING_OF[n], "vss") for n in NODES]
    + [("Xdrv", "vss")]
    + [(e, "vss") for (e, a, b) in EDGE_DEF]
    + [(DUM_OF[n], "vss") for n in NODES]
    + [(e, "vk") for (e, a, b) in EDGE_DEF]
)
r.add_net("vss", vss_pins)
for i, n in enumerate(NODES):
    r.add_net(f"qp{i}", [(RING_OF[n], "qp")])
    r.add_net(f"qn{i}", [(RING_OF[n], "qn")])
r.add_net("shil_clk", [("Xdrv", "in")])

# Power rails and bias
r.add_seg("vss", "metal4", (0.0, 2.0, W, 4.0))
r.add_seg("vdd", "metal4", (0.0, 5.0, W, 7.0))
r.add_seg("vbias", "metal2", (0.0, 8.25, W, 8.75))
r.ports["vss"] = ("metal4", (0.0, 2.0, 2.0, 4.0))
r.ports["vdd"] = ("metal4", (0.0, 5.0, 2.0, 7.0))
r.ports["vbias"] = ("metal2", (0.0, 8.25, 2.0, 8.75))

# M3 power backbone columns in west street (free full height)
for xc, ytop, kind in [(5.0, 113.0, "vss"), (8.0, 125.4, "vdd")]:
    r.add_seg(kind, "metal3", (xc - 1.0, 2.0, xc + 1.0, ytop))
    r.columns.append((xc, 2.0, ytop, kind, 1.0))

VSS_ALLOW = r.rail("vss")
VDD_ALLOW = r.rail("vdd")
r.add_seg("vss", "metal1", (0.0, 10.45, 280.0, 10.75), VSS_ALLOW)
r.add_seg("vss", "metal1", (0.0, 60.45, 280.0, 60.75), VSS_ALLOW)
r.add_seg("vdd", "metal1", (0.0, 25.15, 280.0, 25.45), VDD_ALLOW)
# backbone vias
for kind, cx, y in [("vss", 5.0, 10.6), ("vss", 5.0, 60.6), ("vdd", 8.0, 25.3)]:
    r.via(kind, "via1", cx, y)
    r.via(kind, "via2", cx, y)
for kind, cx, y in [("vss", 5.0, 3.0), ("vdd", 8.0, 6.0)]:
    r.via(kind, "via3", cx, y)
# quad power: M1 stubs to backbones + vias
lay, pr = r.pin("Xdrv", "vss")
r.add_seg("vss", "metal1", (4.0, 112.55, pr[2], 112.85), (pr,), VSS_ALLOW)
r.via("vss", "via1", 5.0, 112.7)
r.via("vss", "via2", 5.0, 112.7)
lay, pr = r.pin("Xdrv", "vdd")
r.add_seg("vdd", "metal1", (7.0, 125.05, pr[2], 125.35), (pr,), VDD_ALLOW)
r.via("vdd", "via1", 8.0, 125.2)
r.via("vdd", "via2", 8.0, 125.2)
# vbias drops: M2 stub from each ring pin south to rail (merge), + M3 island/via2
for inst in RING_X:
    lay, pr = r.pin(inst, "vbias")
    pcx = (pr[0] + pr[2]) / 2
    conn = r.connected_pin_metal(inst, "vbias", "metal2")
    r.add_seg("vbias", "metal2", (pcx - 0.25, 8.25, pcx + 0.25, pr[3]), (pr,), conn)
    if inst == "X00":
        r.add_seg("vbias", "metal3", (pcx - 0.25, 8.5, pcx + 0.25, 9.0), (pr,))
        r.via("vbias", "via2", pcx, 8.75)
# tile vk -> vss (documented NC termination): M2 stub to tile south rail + via1
for e, _, _ in EDGE_DEF:
    ex = r.instances[e].x
    lay, pr = r.pin(e, "vk")
    pcx = (pr[0] + pr[2]) / 2
    r.add_seg("vss", "metal2", (ex + 0.4, pr[1] + 0.05, pcx, pr[3] - 0.05), (pr,))
    r.via("vss", "via1", ex + 0.6, 60.35)


# signals on M5
BANDS = {
    "N00_p": 31.5,
    "N00_n": 34.9,
    "N10_p": 38.3,
    "N10_n": 41.7,
    "N01_p": 45.1,
    "N01_n": 48.5,
    "N11_p": 51.9,
    "N11_n": 55.3,
    "shil_quad": 58.7,
}
for net, y in BANDS.items():
    r.add_seg(net, "metal5", (0.0, y - 0.8, W, y + 0.8))


def route_north_pin(net: str, inst: str, p: str, bandy: float, gapx: float, ystub: float) -> None:
    """M4 north pin -> M4 stub (at ystub) to gap -> via3 -> M3 south column -> band."""
    lay, pr = r.pin(inst, p)
    if lay != "metal4":
        raise ValueError(f"{inst}.{p} is on {lay}")
    pcx = (pr[0] + pr[2]) / 2
    conn = r.connected_pin_metal(inst, p, "metal4")
    west = min(pr[0], gapx)
    r.add_seg(net, "metal4", (west, ystub - 0.25, max(pcx, gapx), ystub + 0.25), (pr,), conn)
    r.via(net, "via3", gapx, ystub)
    r.add_seg(net, "metal3", (gapx - 0.25, ystub - 0.25, gapx + 0.25, ystub + 0.25), (pr,))
    c = r.column(gapx, min(ystub, bandy), max(ystub, bandy), net, allow=(pr,))
    r.vertical(net, c, ystub, bandy, (pr,))
    r.stack_up(net, c, bandy, (pr,))


for n, rn in RING_OF.items():
    x0 = RING_X[rn]
    r.route_m3_pin(n + "_p", rn, "ip", BANDS[n + "_p"], colx=x0 - 0.8)
    r.route_m3_pin(n + "_n", rn, "in", BANDS[n + "_n"], colx=x0 + 59.2, jog_dy0=-0.10, jog_dy1=0.30)
NORTH_GAP = {  # edge -> (bp_gapx, bn_gapx); both exit EAST (short, no spine crossings)
    "E0": (40.0, 42.0),
    "E1": (91.0, 93.0),
    "E2": (141.0, 143.0),
    "E3": (191.0, 193.0),
    "E4": (244.0, 246.0),
    "E5": (284.0, 286.5),
}
for e, a, b in EDGE_DEF:
    for suffix, tA in (("_p", "ap"), ("_n", "an")):
        netA = a + suffix
        r.route_m4_pin(netA, e, tA, BANDS[netA])
    for suffix, tB, gy in (("_p", "bp", 104.5), ("_n", "bn", 103.5)):
        netB = b + suffix
        gapx = NORTH_GAP[e][0 if tB == "bp" else 1]
        route_north_pin(netB, e, tB, BANDS[netB], gapx, gy)
for n in NODES:
    dd = DUM_OF[n]
    r.route_m4_pin(n + "_p", dd, "p", BANDS[n + "_p"])
    r.route_m4_pin(n + "_n", dd, "n", BANDS[n + "_n"])
# shil_quad: quad out (M2) + 4 ring shil_in (M4)
r.route_m2_pin("shil_quad", "Xdrv", "out", BANDS["shil_quad"], colx=44.0)
for n in NODES:
    Rn = RING_OF[n]
    ix = RING_X[Rn]
    r.route_m4_pin("shil_quad", Rn, "shil_in", BANDS["shil_quad"], colx=ix + 0.95, via_dx=0.55)

clock_y = 106.5
for _n, _y in TRUNKS.items():
    r.add_seg(_n, "metal1", (0.0, _y - 0.15, W, _y + 0.15))
    r.ports[_n] = ("metal1", (0.0, _y - 0.15, 2.0, _y + 0.15))

r.add_seg("shil_clk", "metal4", (0.0, clock_y - 0.25, W, clock_y + 0.25))
r.ports["shil_clk"] = ("metal4", (0.0, clock_y - 0.25, 2.0, clock_y + 0.25))


def route_en(net: str, inst: str, p: str, trunky: float) -> None:
    lay, pr = r.pin(inst, p)
    if lay != "metal2":
        raise ValueError(f"{inst}.{p} is on {lay}")
    pcx = (pr[0] + pr[2]) / 2
    pcy = (pr[1] + pr[3]) / 2
    r.via(net, "via2", pcx, pcy)
    r.add_seg(net, "metal3", (pcx - 0.25, pcy - 0.25, pcx + 0.25, pcy + 0.25), (pr,))
    r.vertical(net, pcx, trunky, pcy, (pr,))
    r.via(net, "via2", pcx, trunky)
    r.add_seg(net, "metal2", (0.0, trunky - 0.25, pcx, trunky + 0.25))
    r.ports[net] = ("metal2", (0.0, trunky - 0.25, 2.0, trunky + 0.25))


for idx, (edge_id, _, _) in enumerate(EDGE_DEF):
    route_en(f"enp{idx}", edge_id, "en_pos", 32.5 + idx * 2)
    route_en(f"enn{idx}", edge_id, "en_neg", 33.5 + idx * 2)

r.route_controls()
r.route_m2_pin("shil_clk", "Xdrv", "in", clock_y, colx=12.4, to_m4=True)

for i, rn in enumerate(RING_OF.values()):
    r.route_monitor(f"qp{i}", rn, "qp")
    r.route_monitor(f"qn{i}", rn, "qn")
PIN_ORDER = (
    ["vdd", "vss", "vbias", "shil_clk", "rst", "rstb", "ref_qp", "ref_qn"]
    + [f"{a}{k}" for k in range(6) for a in ("enp", "enn")]
    + [f"{a}{i}" for i in range(4) for a in ("qp", "qn")]
)

COMMANDS = """save target_tile2x2_v2.mag
drc style drc(full)
drc check
drc catchup
puts "=== target_tile2x2_v2 DRC ==="
drc count total
select top cell
foreach {why boxes} [drc listall why] {
  puts "  T2V2_DRC ([llength $boxes]): $why | sample=[lindex $boxes 0]"
}
extract all
ext2spice lvs
ext2spice hierarchy off
ext2spice subcircuit top on
ext2spice -o target_tile2x2_v2_lvs.spice
ext2spice hierarchy on
ext2spice -o target_tile2x2_v2_hier.spice
ext2spice hierarchy off
ext2spice cthresh 0
ext2spice rthresh 0
ext2spice -o target_tile2x2_v2_pex.spice
gds write target_tile2x2_v2.gds
quit -noprompt"""

if __name__ == "__main__":
    r.write(PIN_ORDER, COMMANDS)
    r.reference(
        PIN_ORDER,
        [*RING_OF.values(), *(e for e, _, _ in EDGE_DEF), *DUM_OF.values(), "Xdrv"],
        ["mim_ring_lvs", "tile_edge_lvs"],
        flatten=True,
    )
