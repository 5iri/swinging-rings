# ============================================================================
# bit_cell_v2.tcl — W5C fix (Gate 6 closure): port W4-A3 FF-40 hold/follow fix
# Master TG 2/2 -> 3/3 (Xn_tM/Xp_tM) + slave forward 1/2 -> 2/3 (Xn_3/Xp_3).
# Slave must win the static fight through mux+master TGs against next master
# latch at fast corner. All other geometry/bit-cell topology unchanged.
# ============================================================================
# build_spi_config.tcl — Wave 3 Agent A2 (w3b-spi-config-gds) — v3
# 112-bit SPI config + 16-bit readout shift register, SKY130A, Magic 8.3
# Part 1: spi_bit_cell (38.0 x 12.0 um, 25 FETs: forward/reset/TG l=1.0,
# weak feedback w=0.42 l=2.0 for reliable inter-stage write; master-slave + shadow)
# Part 2: spi_config_112b (4 rows x 28 abutted cells + clock/reset buffer strip)
# Part 3: readout_sr_16b (16 abutted cells + parallel-load TG mux strip)
# DRC discipline v3: l=1.0 (diff/gate pitch 0.645); clocks on M2 (sclk 1.60,
# sclkb 1.10); M3 verticals only; m-net on M4 backbone; gate via1 at pad with
# M1 stub; M2 pitch 0.50; via boxes 0.26/0.28/0.32.
# ============================================================================

proc paint_rect {layer x1 y1 x2 y2} {
    set lx [expr {min($x1, $x2)}]
    set rx [expr {max($x1, $x2)}]
    set by [expr {min($y1, $y2)}]
    set ty [expr {max($y1, $y2)}]
    box values ${lx}um ${by}um ${rx}um ${ty}um
    paint $layer
}

proc put_via1 {cx cy} {
    box values [expr {$cx - 0.13}]um [expr {$cy - 0.13}]um [expr {$cx + 0.13}]um [expr {$cy + 0.13}]um
    sky130::via1_draw
}

proc put_via2 {cx cy} {
    box values [expr {$cx - 0.14}]um [expr {$cy - 0.14}]um [expr {$cx + 0.14}]um [expr {$cy + 0.14}]um
    sky130::via2_draw
}

proc put_via3 {cx cy} {
    box values [expr {$cx - 0.16}]um [expr {$cy - 0.16}]um [expr {$cx + 0.16}]um [expr {$cy + 0.16}]um
    sky130::via3_draw
}

proc put_port {name layer x1 y1 x2 y2 port_idx} {
    box values ${x1}um ${y1}um ${x2}um ${y2}um
    label $name c $layer
    port make $port_idx
}

proc place_fet {devtype instname cx cy w l} {
    box values 0um 0um 0um 0um
    magic::gencell sky130::sky130_fd_pr__${devtype} $instname \
        w $w l $l nf 1 m 1 guard 0 topc 0 botc 1 conn_gates 0 \
        full_metal 1 viasrc 100 viadrn 100 viagate 100 doports 0
    select cell $instname
    set bb [box values]
    set x1 [magic::i2u [lindex $bb 0]]
    set y1 [magic::i2u [lindex $bb 1]]
    set x2 [magic::i2u [lindex $bb 2]]
    set y2 [magic::i2u [lindex $bb 3]]
    set cur_cx [expr {($x1 + $x2) / 2.0}]
    set is_pfet [string match "pfet*" $devtype]
    set pad [expr {$is_pfet ? 0.49 : 0.285}]
    set cur_cy [expr {$y2 - ($w / 2.0 + $pad)}]
    move e [expr {$cx - $cur_cx}]um
    move n [expr {$cy - $cur_cy}]um
    select clear
}

proc m2trunk {y x1 x2} {
    paint_rect metal2 $x1 [expr {$y - 0.14}] $x2 [expr {$y + 0.14}]
}
proc m3vert {x y1 y2} {
    paint_rect metal3 [expr {$x - 0.20}] $y1 [expr {$x + 0.20}] $y2
}
proc diff_island_via1 {x y} {
    if {$y == 3.2} { set y 3.26 }
    paint_rect metal2 [expr {$x - 0.15}] [expr {$y - 0.20}] [expr {$x + 0.15}] [expr {$y + 0.20}]
    put_via1 $x $y
}
proc gate_island {x y} {
    paint_rect metal2 [expr {$x - 0.15}] [expr {$y - 0.15}] [expr {$x + 0.15}] [expr {$y + 0.15}]
    put_via1 $x $y
}

# ============================================================================
# PART 1: spi_bit_cell_v2 (W=40, H=12, 27 FETs, non-inverting cfg)
# ============================================================================
cellname create spi_bit_cell_v2
load spi_bit_cell_v2

set W 40.0
set H 12.0
set cyN 3.2
set cyP 8.7

paint_rect nwell 0.00 5.70 $W $H

paint_rect metal1 0.00 10.90 $W 11.70
paint_rect nsd    0.50 11.05 39.50 11.55
paint_rect li     0.60 11.10 39.40 11.50
for {set tx 1.0} {$tx <= 39.01} {set tx [expr {$tx + 1.0}]} {
    paint_rect nsc  [expr {$tx - 0.085}] 11.215 [expr {$tx + 0.085}] 11.385
    box values [expr {$tx - 0.085}]um 11.215um [expr {$tx + 0.085}]um 11.385um
    sky130::mcon_draw horz
}

paint_rect metal1 0.00 0.20 $W 1.00
paint_rect psd    0.50 0.35 39.50 0.85
paint_rect li     0.60 0.40 39.40 0.80
for {set tx 1.0} {$tx <= 39.01} {set tx [expr {$tx + 1.0}]} {
    paint_rect psc  [expr {$tx - 0.085}] 0.515 [expr {$tx + 0.085}] 0.685
    box values [expr {$tx - 0.085}]um 0.515um [expr {$tx + 0.085}]um 0.685um
    sky130::mcon_draw horz
}

# --- Devices (forward/reset/TG l=1.0, diffs at cx+/-0.645;
# weak feedback w=0.42 l=2.0, diffs at cx+/-1.145) ---
place_fet nfet_01v8 Xn_rst  2.0 $cyN 1.0 1.0
place_fet nfet_01v8 Xn_cs   4.8 $cyN 1.0 1.0
place_fet nfet_01v8 Xn_1    7.6 $cyN 1.0 1.0
place_fet nfet_01v8 Xn_2   10.4 $cyN 0.42 2.0
place_fet nfet_01v8 Xn_3   13.2 $cyN 2.0 1.0
place_fet nfet_01v8 Xn_4   16.0 $cyN 0.42 2.0
place_fet nfet_01v8 Xn_5   18.8 $cyN 1.0 1.0
place_fet nfet_01v8 Xn_6   21.6 $cyN 0.42 2.0
place_fet nfet_01v8 Xn_tM  24.4 $cyN 3.0 1.0
place_fet nfet_01v8 Xn_tS  27.2 $cyN 2.0 1.0
place_fet nfet_01v8 Xn_tL  30.0 $cyN 2.0 1.0
place_fet nfet_01v8 Xn_rM  32.8 $cyN 2.0 1.0
place_fet nfet_01v8 Xn_rL  35.6 $cyN 2.0 1.0
place_fet nfet_01v8 Xn_7   38.4 $cyN 1.0 1.0
place_fet pfet_01v8 Xp_rst  2.0 $cyP 2.0 1.0
place_fet pfet_01v8 Xp_cs   4.8 $cyP 2.0 1.0
place_fet pfet_01v8 Xp_1    7.6 $cyP 2.0 1.0
place_fet pfet_01v8 Xp_2   10.4 $cyP 0.42 2.0
place_fet pfet_01v8 Xp_3   13.2 $cyP 3.0 1.0
place_fet pfet_01v8 Xp_4   16.0 $cyP 0.42 2.0
place_fet pfet_01v8 Xp_5   18.8 $cyP 2.0 1.0
place_fet pfet_01v8 Xp_6   21.6 $cyP 0.42 2.0
place_fet pfet_01v8 Xp_tM  24.4 $cyP 3.0 1.0
place_fet pfet_01v8 Xp_tS  27.2 $cyP 2.0 1.0
place_fet pfet_01v8 Xp_tL  30.0 $cyP 2.0 1.0
place_fet pfet_01v8 Xp_rS  32.8 $cyP 2.0 1.0
place_fet pfet_01v8 Xp_7   38.4 $cyP 2.0 1.0

# --- N supply jogs (xd0 -> VSS), M1 0.23 wide (west offset 0.745 for N) ---
foreach xd {1.255 4.055 6.855 9.155 12.455 14.755 18.055 20.355 32.055 34.855 37.655} {
    paint_rect metal1 [expr {$xd - 0.115}] 1.00 [expr {$xd + 0.115}] $cyN
}
# --- P supply jogs (xd1 -> VDD), M1 0.23 wide ---
foreach xd {2.645 5.445 8.245 11.545 13.845 17.145 19.445 22.745 33.445 39.045} {
    paint_rect metal1 [expr {$xd - 0.115}] $cyP [expr {$xd + 0.115}] 10.90
}

# --- M2 trunks (0.28 wide) ---
m2trunk 3.78  4.0 32.0
m2trunk 4.27  1.0 37.0
m2trunk 4.72  0.0 $W
m2trunk 5.24  0.0 $W
m2trunk 5.70  3.0 32.5
m2trunk 6.20 10.0 34.0
m2trunk 6.70  0.0 6.5
m2trunk 6.70  9.0 $W
m2trunk 9.38 13.0 37.0
m2trunk 10.00 18.0 39.75
m2trunk 10.85 37.0 39.9
# --- M2 clock buses (0.28 wide, full width) ---
m2trunk 1.60  0.0 $W
m2trunk 1.10  0.0 $W

# --- d_in M3 horizontal (0.40 wide) ---
paint_rect metal3 5.33 10.51 24.0 10.91

# --- M4 m-net backbone (0.40 wide) ---
paint_rect metal4 8.83 2.90 33.35 3.30

# --- Signal diff islands (M2 0.30 + via1) ---
foreach {x y} {11.545 3.2  25.045 3.2  33.445 3.2} {
    diff_island_via1 $x $y
}
# mb N islands shifted south (y3.20) to clear restored trunk via2s
foreach {x y} {8.245 3.20  26.555 3.20} {
    paint_rect metal2 [expr {$x - 0.15}] [expr {$y - 0.15}] [expr {$x + 0.15}] [expr {$y + 0.15}]
    put_via1 $x $y
}
foreach {x y} {25.045 8.7} {
    paint_rect metal2 [expr {$x - 0.15}] [expr {$y - 0.15}] [expr {$x + 0.15}] [expr {$y + 0.15}]
    put_via1 $x $y
}
# weak-P S/D islands shifted north (y8.82) to clear gate-M1 diagonal
foreach {x y} {9.255 8.82} {
    paint_rect metal2 [expr {$x - 0.15}] [expr {$y - 0.15}] [expr {$x + 0.15}] [expr {$y + 0.15}]
    put_via1 $x $y
}
foreach {x y} {6.955 8.7  26.555 8.7} {
    paint_rect metal2 [expr {$x - 0.15}] [expr {$y - 0.15}] [expr {$x + 0.15}] [expr {$y + 0.15}]
    put_via1 $x $y
}
diff_island_via1 2.645 3.2
paint_rect metal2 1.205 8.55 1.505 8.85
paint_rect metal1 1.15 8.55 1.60 8.85
paint_rect metal1 1.10 8.40 1.65 9.00
put_via1 1.30 8.7
put_via1 1.41 8.7
diff_island_via1 5.445 3.2
paint_rect metal2 4.005 8.55 4.305 8.85
put_via1 4.155 8.7
foreach {x y} {17.145 3.2  27.845 3.2} {
    diff_island_via1 $x $y
}
foreach {x y} {14.855 8.82  27.845 8.7} {
    paint_rect metal2 [expr {$x - 0.15}] [expr {$y - 0.15}] [expr {$x + 0.15}] [expr {$y + 0.15}]
    put_via1 $x $y
}
paint_rect metal2 32.30 8.55 32.60 8.85
put_via1 32.45 8.7
diff_island_via1 13.845 3.2
foreach {x y} {12.555 8.7  29.355 8.7} {
    paint_rect metal2 [expr {$x - 0.15}] [expr {$y - 0.15}] [expr {$x + 0.15}] [expr {$y + 0.15}]
    put_via1 $x $y
}
diff_island_via1 22.745 3.2
foreach {x y} {20.455 8.82} {
    paint_rect metal2 [expr {$x - 0.15}] [expr {$y - 0.15}] [expr {$x + 0.15}] [expr {$y + 0.15}]
    put_via1 $x $y
}
foreach {x y} {37.755 8.7} {
    paint_rect metal2 [expr {$x - 0.15}] [expr {$y - 0.15}] [expr {$x + 0.15}] [expr {$y + 0.15}]
    put_via1 $x $y
}
diff_island_via1 19.445 3.2
diff_island_via1 36.245 3.2
diff_island_via1 39.045 3.2
paint_rect metal2 18.005 8.55 18.305 8.85
put_via1 18.155 8.7
diff_island_via1 23.755 3.2
paint_rect metal2 23.605 8.55 23.905 8.85
put_via1 23.755 8.7

# --- M3 verticals (0.34 wide) with via2 at both ends ---
# m: N stubs + P drops + gate vert; via3 to backbone at y3.10
m3vert 9.0 2.85 8.03
put_via2 9.0 2.85
put_via3 9.0 3.10
m3vert 11.545 2.60 3.35
put_via2 11.545 3.26
put_via3 11.545 3.10
m3vert 9.255 2.60 8.90
put_via2 9.255 8.82
put_via3 9.255 3.10
m3vert 25.045 2.60 8.90
put_via2 25.045 3.26
put_via2 25.045 8.7
put_via3 25.045 3.10
m3vert 33.445 2.60 3.35
put_via2 33.445 3.26
put_via3 33.445 3.10
# mb
m3vert 6.955 3.56 8.90
put_via2 6.955 3.78
put_via2 6.955 8.7
m3vert 26.555 3.05 8.90
put_via2 26.555 3.20
put_via2 26.555 3.78
put_via2 26.555 8.7
m3vert 8.245 3.05 3.89
put_via2 8.245 3.20
put_via2 8.245 3.78
# (removed orphan stub at 27.055; NtS-D now shares M3 vert at 26.555)
# rst
m3vert 1.355 4.06 8.90
put_via2 1.355 4.20
put_via2 1.355 8.7
m3vert 2.645 3.05 4.42
put_via2 2.645 3.26
put_via2 2.645 4.20
# cslb
m3vert 4.155 5.56 8.90
put_via2 4.155 5.74
put_via2 4.155 8.7
m3vert 5.445 3.05 5.84
put_via2 5.445 3.26
put_via2 5.445 5.74
# s
m3vert 14.855 6.06 8.90
put_via2 14.855 6.20
put_via2 14.855 8.82
m3vert 17.145 3.05 6.34
put_via2 17.145 3.26
put_via2 17.145 6.20
m3vert 27.845 3.05 8.90
put_via2 27.845 3.26
put_via2 27.845 6.20
put_via2 27.845 8.7
# q
m3vert 12.555 6.56 8.90
put_via2 12.555 6.70
put_via2 12.555 8.7
m3vert 13.845 3.05 6.84
put_via2 13.845 3.26
put_via2 13.845 6.70
m3vert 29.355 6.56 8.90
put_via2 29.355 6.70
put_via2 29.355 8.7
# l
m3vert 20.455 8.55 9.44
put_via2 20.455 8.82
put_via2 20.455 9.38
m3vert 22.745 3.05 9.44
put_via2 22.745 3.26
put_via2 22.745 9.38
# (Xp_rL removed; l-NrL N drain now at 36.245)
m3vert 36.245 3.05 9.44
put_via2 36.245 3.26
put_via2 36.245 9.38
# cbi (was cfg): P drop + N drop (M3) -> now internal cbi trunk y10.00
m3vert 18.155 8.55 10.14
put_via2 18.155 8.7
put_via2 18.155 10.00
m3vert 19.445 3.05 10.14
put_via2 19.445 3.26
put_via2 19.445 10.00
# cfg buffered output: P drain (37.755) riser to top port + N drain (39.045)
m3vert 37.755 8.55 12.00
put_via2 37.755 8.7
put_via2 37.755 10.85
m3vert 39.045 3.05 10.99
put_via2 39.045 3.26
put_via2 39.045 10.85
# cbi gate feed vertical at x39.75 to new inverter gates (east to clear 39.045)
m3vert 39.75 2.075 10.14
put_via2 39.75 2.075
put_via2 39.75 2.60
put_via2 39.75 7.60
put_via2 39.75 10.00
# d: merged N+P + Vd2
m3vert 23.755 3.05 10.91
put_via2 23.755 3.26
put_via2 23.755 8.7
m3vert 5.50 6.56 10.91
put_via2 5.50 6.70

# --- M1 special verticals (cfg N side now on M3, see below) ---
# s PrS-D: M2 island + M3 vert to trunk (M1 vert would short Xp_rS gate pad)
put_via1 32.38 8.70
put_via2 32.45 8.70
m3vert 32.45 6.20 8.90
put_via2 32.45 6.20
# q NtL-D (M1 vert x29.55)
paint_rect metal1 29.46 3.20 29.64 6.70
put_via1 29.55 3.20
put_via1 29.55 6.70
# Xp_tL-S (l) P island + tie to l M3 vert
paint_rect metal2 30.50 8.55 30.80 8.85
put_via1 30.65 8.70
put_via2 30.65 8.70
# l NtL-S: M2 island + M3 vert (M1 vert would short Xp_tL gate pad)
paint_rect metal2 30.35 3.05 30.65 3.35
put_via1 30.50 3.20
put_via2 30.65 3.20
m3vert 30.65 3.20 9.38
put_via2 30.65 9.38
# NrM gate short M1 stub
paint_rect metal1 32.71 2.10 32.89 2.70
put_via1 32.80 2.10
put_via1 32.80 2.70

# --- Gate taps ---
# N gates: M1 stub (pad->via at (gx,2.075)) + M2 island + M2 jogs + via2 + M3 vert
foreach {gx gtop corr tky} {
    2.0 2.55 3.4 5.20
    4.8 2.55 6.2 4.75
    7.6 2.55 9.0 3.10
    10.4 2.80 9.97 3.78
    13.2 2.55 14.6 6.20
    16.0 2.80 17.9 6.70
    18.8 2.55 20.2 9.38
} {
    paint_rect metal1 [expr {$gx - 0.09}] 2.075 [expr {$gx + 0.09}] $gtop
    gate_island $gx 2.075
    paint_rect metal2 $gx 1.93 $corr 2.21
    paint_rect metal2 [expr {$corr - 0.14}] 2.0 [expr {$corr + 0.14}] 2.90
    put_via2 $corr 2.85
    m3vert $corr 2.85 $tky
    put_via2 $corr $tky
}
# N6 gate (cfg): custom tap to shared vert x19.3 (routes OVER col18.8 l-jog)
paint_rect metal1 21.51 2.075 21.69 2.80
gate_island 21.6 2.075
paint_rect metal2 21.45 1.925 21.75 3.33
paint_rect metal2 19.16 3.20 21.75 3.46
paint_rect metal2 19.16 2.60 19.44 3.25
put_via2 19.3 2.60
m3vert 19.3 2.60 10.00
put_via2 19.3 10.00
# P gates: M1 stub (via (gx,6.90)->pad) + M2 island + M2 jog @7.15 + via2 + M3 vert
foreach {gx gtop corr tky} {
    2.0 7.60 3.4 5.20
    4.8 7.60 6.2 4.75
    7.6 7.60 9.0 3.10
    10.4 8.35 9.97 3.78
    13.2 7.60 14.6 6.20
    16.0 8.35 17.9 6.70
    18.8 7.60 20.2 9.38
} {
    paint_rect metal1 [expr {$gx - 0.09}] 6.90 [expr {$gx + 0.09}] $gtop
    gate_island $gx 7.60
    paint_rect metal2 $gx 7.45 $corr 7.75
    put_via2 $corr 7.60
    m3vert $corr $tky 7.75
    put_via2 $corr $tky
}
# P6 gate (cfg): M1 vertical ties P stub to N stub (no M2 jog; avoids l-net short)
paint_rect metal1 21.51 6.90 21.69 8.35
gate_island 21.6 7.60
paint_rect metal1 21.51 2.55 21.69 6.90
# NtM gate (sclkb via M3 jump): via at gate + M2 jog east to 25.0 + via2s + M3 vert
# (stub extended to 1.60 to meet w=3 poly overhang, as in W4-A3 fix)
paint_rect metal1 24.31 1.60 24.49 2.80
gate_island 24.4 2.075
paint_rect metal2 24.25 1.93 25.15 2.21
paint_rect metal2 24.86 0.96 25.14 1.24
put_via2 25.0 2.075
put_via2 25.0 1.10
m3vert 25.0 1.10 2.24
# NtS gate (sclk is M2 now? No: sclk=M2 bus @1.60; NtS-G=sclk -> M2 vert south
paint_rect metal1 27.11 2.075 27.29 2.55
gate_island 27.2 2.075
paint_rect metal2 27.06 1.46 27.34 2.225
# PtM gate (sclk M2 bus): via at gate + M2 jog east + via2 + M3 vert to bus
paint_rect metal1 24.31 6.90 24.49 8.00
gate_island 24.4 7.60
paint_rect metal2 24.25 7.45 25.95 7.75
put_via2 25.8 7.60
m3vert 25.8 1.60 7.75
put_via2 25.8 1.60
# PtS gate (sclkb M2 bus): via at gate + M2 jog east + via2 + M3 vert to bus
paint_rect metal1 27.11 6.90 27.29 8.00
gate_island 27.2 7.60
paint_rect metal2 27.05 7.45 28.75 7.75
put_via2 28.6 7.60
m3vert 28.6 1.10 7.75
put_via2 28.6 1.10
# NtL gate (cs): via at gate + M2 jog east to 31.4
paint_rect metal1 29.91 2.075 30.09 2.55
gate_island 30.0 2.075
paint_rect metal2 29.86 1.93 31.55 2.21
paint_rect metal2 31.26 2.0 31.54 2.90
put_via2 31.4 2.85
m3vert 31.4 2.85 4.90
put_via2 31.4 4.75
# PtL gate (cslb): via at gate + M2 jog east to 32.25
paint_rect metal1 29.91 6.90 30.09 8.00
gate_island 30.0 7.60
paint_rect metal2 29.85 7.45 32.25 7.75
put_via2 31.7 7.60
m3vert 31.7 5.56 7.75
put_via2 31.7 5.72
# NrM gate already stubbed; M2 jog + vert
paint_rect metal2 32.65 1.93 34.35 2.21
paint_rect metal2 34.06 2.0 34.34 2.90
put_via2 34.2 2.85
m3vert 34.2 2.85 4.42
put_via2 34.2 4.20
# NrL gate (rst): M2-only jog east to rst trunk (no M3 to save spacing)
paint_rect metal1 35.51 2.075 35.69 2.55
gate_island 35.6 2.075
paint_rect metal2 35.46 1.93 36.95 2.21
paint_rect metal2 36.66 2.0 36.94 4.41
# PrS gate (rst_n): jog east to 35.3, own vert (moved west to clear new l vert at 36.245)
paint_rect metal1 32.71 6.90 32.89 7.60
gate_island 32.8 7.60
paint_rect metal2 32.65 7.45 35.45 7.75
put_via2 35.3 7.60
m3vert 35.3 5.06 7.75
put_via2 35.3 5.20
# N7 gate (cbi): M1 stub + M2 jog east to 39.75 + via2s
paint_rect metal1 38.31 2.075 38.49 2.80
gate_island 38.4 2.075
paint_rect metal2 38.26 1.93 39.90 2.21
# P7 gate (cbi): M1 stub + M2 jog east to 39.75 + via2s
paint_rect metal1 38.31 6.90 38.49 8.00
gate_island 38.4 7.60
paint_rect metal2 38.26 7.45 39.90 7.75

# --- Cell ports (order must match ref LVS subckt) ---
put_port d_in    metal2 0.0 6.56 0.8 6.84 1
put_port sclk    metal2 0.0 1.46 0.8 1.74 2
put_port sclkb   metal2 0.0 0.96 0.8 1.24 3
put_port cs_latch metal2 0.0 4.58 0.8 4.86 4
put_port rst_n   metal2 0.0 5.06 0.8 5.34 5
put_port q_shift metal2 39.2 6.56 40.0 6.84 6
put_port cfg_out metal3 37.555 11.60 37.955 12.00 7
put_port vdd     metal1 0.0 10.90 0.8 11.70 8
put_port vss     metal1 0.0 0.20 0.8 1.00 9

save spi_bit_cell_v2.mag
drc style drc(full)
drc check
drc catchup
puts "=== spi_bit_cell DRC ==="
drc count total
select top cell
set fh [open "drc_full.txt" w]
foreach {why boxes} [drc listall why] {
    puts "  BIT_DRC ([llength $boxes]): $why | sample=[lindex $boxes 0]"
    puts $fh "WHY: $why COUNT=[llength $boxes]"
    foreach b $boxes {
        puts $fh "  B [expr {[lindex $b 0]/200.0}] [expr {[lindex $b 1]/200.0}] [expr {[lindex $b 2]/200.0}] [expr {[lindex $b 3]/200.0}]"
    }
}
close $fh

extract all
ext2spice lvs
ext2spice hierarchy off
ext2spice subcircuit top on
ext2spice -o spi_bit_cell_v2_lvs.spice
ext2spice hierarchy on
ext2spice cthresh 0
ext2spice rthresh 0
ext2spice -o spi_bit_cell_v2_pex.spice

gds write spi_bit_cell_v2.gds
puts "=== spi_bit_cell_v2 done ==="

# --- save gencell children so top-level sessions can load them ---
foreach c [cellname list allcells] {
    if {[string match "sky130_fd_pr__*" $c]} {
        load $c
        save
    }
}
puts "=== gencells saved ==="
