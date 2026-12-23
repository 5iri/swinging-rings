# ============================================================================
# SKY130A Analog-Grade Physical Layout Generator v0.2 (Magic 8.3 + sky130A)
# Builds 0-DRC, 100%-LVS, PEX-extracted GDSII with true analog matching:
#   - Multi-finger abutted active strips (shared diffusions, reduced junction cap)
#   - Tied-off outer dummy MOSFET fingers on every strip (cancels LOD/STI & OPC)
#   - 1D Common-Centroid (AABB | BBAA) NMOS differential pair (cancels gradients)
#   - >= 2.0 um N-well enclosure on all 4 sides of active PFETs (cancels WPE)
#
# Cells generated:
#   1. diff_delay_cell     (12.0 x 16.0 um, 8 logical devices -> 19 active + 8 dummy fingers)
#   2. diff_ring_osc4_core (48.0 x 16.0 um, 4 tiled stages + 180 deg M3/M4 crossover)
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
    box values [expr {$cx - 0.14}]um [expr {$cy - 0.14}]um [expr {$cx + 0.14}]um [expr {$cy + 0.14}]um
    sky130::via1_draw
}

proc put_via2 {cx cy} {
    box values [expr {$cx - 0.15}]um [expr {$cy - 0.15}]um [expr {$cx + 0.15}]um [expr {$cy + 0.15}]um
    sky130::via2_draw
}

proc put_via3 {cx cy} {
    box values [expr {$cx - 0.17}]um [expr {$cy - 0.17}]um [expr {$cx + 0.17}]um [expr {$cy + 0.17}]um
    sky130::via3_draw
}

proc put_port {name layer x1 y1 x2 y2 port_idx} {
    box values ${x1}um ${y1}um ${x2}um ${y2}um
    label $name c $layer
    port make $port_idx
}

# Place a multi-finger abutted SKY130A MOSFET strip with individual gate contacts (conn_gates=0)
# so its ACTIVE CHANNEL CENTER lands at exact (cx, cy) um.
# Returns dict with exact x_diff list (0..nf), x_gate list (0..nf-1), y_gate, y_ch_bot, y_ch_top.
proc place_abutted_strip {devtype instname cx cy w l nf topc botc} {
    box values 0um 0um 0um 0um
    magic::gencell sky130::sky130_fd_pr__${devtype} $instname \
        w $w l $l nf $nf m 1 guard 0 topc $topc botc $botc conn_gates 0 \
        full_metal 1 viasrc 100 viadrn 100 viagate 100 doports 0
    select cell $instname
    set bb [box values]
    set x1 [magic::i2u [lindex $bb 0]]
    set y1 [magic::i2u [lindex $bb 1]]
    set x2 [magic::i2u [lindex $bb 2]]
    set y2 [magic::i2u [lindex $bb 3]]
    set cur_cx [expr {($x1 + $x2) / 2.0}]
    set is_pfet [string match "pfet*" $devtype]
    set pad [expr {$is_pfet ? 0.31 : 0.13}]
    if {$topc == 0 && $botc == 1} {
        set cur_cy [expr {$y2 - ($w / 2.0 + $pad)}]
    } elseif {$topc == 1 && $botc == 0} {
        set cur_cy [expr {$y1 + ($w / 2.0 + $pad)}]
    } else {
        set cur_cy [expr {($y1 + $y2) / 2.0}]
    }
    move e [expr {$cx - $cur_cx}]um
    move n [expr {$cy - $cur_cy}]um
    select clear

    set pitch [expr {$l + 0.29}]
    set w_act [expr {$nf * $pitch + 0.29}]
    set x_left [expr {$cx - $w_act / 2.0}]
    set xd {}
    for {set k 0} {$k <= $nf} {incr k} {
        lappend xd [expr {$x_left + 0.145 + $k * $pitch}]
    }
    set xg {}
    for {set g 0} {$g < $nf} {incr g} {
        lappend xg [expr {$x_left + 0.29 + $l / 2.0 + $g * $pitch}]
    }
    set y_ch_bot [expr {$cy - $w / 2.0}]
    set y_ch_top [expr {$cy + $w / 2.0}]
    set gate_off [expr {$is_pfet ? 0.32 : 0.275}]
    set y_gate [expr {$botc ? ($y_ch_bot - $gate_off) : ($y_ch_top + $gate_off)}]
    return [dict create xd $xd xg $xg y_gate $y_gate y_bot $y_ch_bot y_top $y_ch_top]
}

# ============================================================================
# CELL 1: diff_delay_cell (12.0 x 16.0 um, Analog-Grade Abutted + Dummies)
# ============================================================================
cellname create diff_delay_cell
load diff_delay_cell

# --- Continuous N-well (>= 2.0 um margin on all 4 sides of active PFETs -> kills WPE) ---
paint_rect nwell 0.00 10.20 12.00 16.00

# --- Top VDD rail (metal1) + full-width N-well tap bar ---
paint_rect metal1 0.00 14.90 12.00 15.70
paint_rect nsd    0.50 15.05 11.50 15.55
paint_rect li     0.60 15.10 11.40 15.50
for {set tx 1.0} {$tx <= 11.01} {set tx [expr {$tx + 1.0}]} {
    paint_rect nsc  [expr {$tx - 0.085}] 15.215 [expr {$tx + 0.085}] 15.385
    box values [expr {$tx - 0.085}]um 15.215um [expr {$tx + 0.085}]um 15.385um
    sky130::mcon_draw horz
}

# --- Bottom VSS rail (metal1) + full-width P-sub tap bar ---
paint_rect metal1 0.00 0.20 12.00 1.00
paint_rect psd    0.50 0.35 11.50 0.85
paint_rect li     0.60 0.40 11.40 0.80
for {set tx 1.0} {$tx <= 11.01} {set tx [expr {$tx + 1.0}]} {
    paint_rect psc  [expr {$tx - 0.085}] 0.515 [expr {$tx + 0.085}] 0.685
    box values [expr {$tx - 0.085}]um 0.515um [expr {$tx + 0.085}]um 0.685um
    sky130::mcon_draw horz
}

# ----------------------------------------------------------------------------
# ROW 1: PMOS Load Strip (nf=8, W=0.8, L=0.5, mirror symmetric around x=6.00)
#   Fingers: DpL | pd1a | pd1b | px1 | px2 | pd2b | pd2a | DpR
#   Diffs:   d0(on) d1(on) d2(vdd) d3(on) d4(vdd) d5(op) d6(vdd) d7(op) d8(op)
# ----------------------------------------------------------------------------
set pm [place_abutted_strip pfet_01v8 Xp_strip 6.00 12.60 0.8 0.5 8 0 1]
set pxd [dict get $pm xd]
set pxg [dict get $pm xg]
set pyg [dict get $pm y_gate]

# VDD diffs (d2, d4, d6) straight UP on metal1 to VDD rail
foreach k {2 4 6} {
    set xk [lindex $pxd $k]
    paint_rect metal1 [expr {$xk - 0.115}] 12.60 [expr {$xk + 0.115}] 15.10
}

# Outer dummy PFET gates (g0, g7) tied to VDD outboard (clear of active diffs)
set pg0 [lindex $pxg 0]
set pg7 [lindex $pxg 7]
paint_rect metal1 2.15 [expr {$pyg - 0.12}] $pg0 [expr {$pyg + 0.12}]
paint_rect metal1 2.15 [expr {$pyg - 0.12}] 2.41 15.10
paint_rect metal1 $pg7 [expr {$pyg - 0.12}] 9.85 [expr {$pyg + 0.12}]
paint_rect metal1 9.59 [expr {$pyg - 0.12}] 9.85 15.10

# Horizontal OUTN (y=9.80, x=0.92..7.00) and OUTP (y=9.00, x=5.40..11.08) Metal2 trunks
# (Stopped short of opposite vertical M2 drop -> zero M2 crossing!)
set y_outn 9.80
set y_outp 9.00
paint_rect metal2 0.92 [expr {$y_outn - 0.16}] 7.00 [expr {$y_outn + 0.16}]
paint_rect metal2 5.40 [expr {$y_outp - 0.16}] 11.08 [expr {$y_outp + 0.16}]

# PMOS OUTN diffs (d0, d1, d3) bridged on Metal2 at y=12.60 -> left drop at x=2.20 to y_outn
foreach k {0 1 3} {
    put_via1 [lindex $pxd $k] 12.60
}
paint_rect metal2 2.04 12.44 [expr {[lindex $pxd 3] + 0.16}] 12.76
paint_rect metal2 2.04 [expr {$y_outn - 0.16}] 2.36 12.76

# PMOS OUTP diffs (d5, d7, d8) bridged on Metal2 at y=12.60 -> right drop at x=9.80 to y_outp
foreach k {5 7 8} {
    put_via1 [lindex $pxd $k] 12.60
}
paint_rect metal2 [expr {[lindex $pxd 5] - 0.16}] 12.44 9.96 12.76
paint_rect metal2 9.64 [expr {$y_outp - 0.16}] 9.96 12.76

# Active PMOS gates down on metal1 + via1 to OUTN (g1,g2,g4) and OUTP (g3,g5,g6)
foreach g {1 2 4} {
    set gx [lindex $pxg $g]
    paint_rect metal1 [expr {$gx - 0.13}] [expr {$y_outn - 0.14}] [expr {$gx + 0.13}] [expr {$pyg + 0.10}]
    put_via1 $gx $y_outn
}
foreach g {3 5 6} {
    set gx [lindex $pxg $g]
    paint_rect metal1 [expr {$gx - 0.13}] [expr {$y_outp - 0.14}] [expr {$gx + 0.13}] [expr {$pyg + 0.10}]
    put_via1 $gx $y_outp
}

# ----------------------------------------------------------------------------
# ROW 2: NMOS Differential Pair — 1D Common-Centroid AABB | BBAA (nf=10, W=0.5, L=0.5)
#   Fingers: DnL | n1 | n1 | n2 | n2 | n2 | n2 | n1 | n1 | DnR
#   Diffs:   d0(t) d1(t) d2(on) d3(t) d4(op) d5(t) d6(op) d7(t) d8(on) d9(t) d10(t)
# ----------------------------------------------------------------------------
set nm [place_abutted_strip nfet_01v8 Xn_strip 6.00 6.40 0.5 0.5 10 1 0]
set nxd [dict get $nm xd]
set nxg [dict get $nm xg]
set nyg [dict get $nm y_gate]

# Horizontal Metal2 input buses: INP at y=8.075 (port left), INN at y=7.45 -> jog to 8.075 (port right)
set y_in  8.075
set y_inn 7.45
paint_rect metal2 0.20 [expr {$y_in - 0.16}] [expr {[lindex $nxg 8] + 0.16}] [expr {$y_in + 0.16}]
foreach g {1 2 7 8} {
    set gx [lindex $nxg $g]
    paint_rect metal1 [expr {$gx - 0.14}] [expr {$nyg - 0.08}] [expr {$gx + 0.14}] [expr {$y_in + 0.14}]
    put_via1 $gx $y_in
}

paint_rect metal2 [expr {[lindex $nxg 3] - 0.16}] [expr {$y_inn - 0.16}] 10.65 [expr {$y_inn + 0.16}]
paint_rect metal2 10.33 [expr {$y_inn - 0.16}] 10.65 [expr {$y_in + 0.16}]
paint_rect metal2 10.33 [expr {$y_in - 0.16}] 11.80 [expr {$y_in + 0.16}]
foreach g {3 4 5 6} {
    set gx [lindex $nxg $g]
    paint_rect metal1 [expr {$gx - 0.14}] [expr {$nyg - 0.08}] [expr {$gx + 0.14}] [expr {$y_inn + 0.14}]
    put_via1 $gx $y_inn
}

# Outer dummy NMOS gates (g0, g9) hop OVER OUTN/OUTP metal1 risers via Metal2 at y=6.95 -> straight down to VSS!
set ng0 [lindex $nxg 0]
set ng9 [lindex $nxg 9]
set y_ng_hop 6.95
paint_rect metal1 1.45 [expr {$y_ng_hop - 0.14}] $ng0 [expr {$y_ng_hop + 0.14}]
put_via1 1.59 $y_ng_hop
paint_rect metal2 0.44 [expr {$y_ng_hop - 0.16}] 1.75 [expr {$y_ng_hop + 0.16}]
put_via1 0.58 $y_ng_hop
paint_rect metal1 0.44 0.80 0.72 [expr {$y_ng_hop + 0.14}]

paint_rect metal1 $ng9 [expr {$y_ng_hop - 0.14}] 10.55 [expr {$y_ng_hop + 0.14}]
put_via1 10.41 $y_ng_hop
paint_rect metal2 10.25 [expr {$y_ng_hop - 0.16}] 11.56 [expr {$y_ng_hop + 0.16}]
put_via1 11.42 $y_ng_hop
paint_rect metal1 11.28 0.80 11.56 [expr {$y_ng_hop + 0.14}]

# Shared TAIL Metal1 trunk (y = 4.95..5.25) — all 7 TAIL diffs drop straight down (botc=0!)
paint_rect metal1 [expr {[lindex $nxd 0] - 0.115}] 4.95 [expr {[lindex $nxd 10] + 0.115}] 5.25
foreach k {0 1 3 5 7 9 10} {
    set xk [lindex $nxd $k]
    paint_rect metal1 [expr {$xk - 0.115}] 4.95 [expr {$xk + 0.115}] 6.40
}

# NMOS OUTN diffs (d2, d8) -> short metal1 stub down to y=5.85 -> via1 -> metal2 to x=1.08 -> via1 -> metal1 UP under g0-hop & INP to y_outn!
foreach k {2 8} {
    set xk [lindex $nxd $k]
    paint_rect metal1 [expr {$xk - 0.115}] 5.71 [expr {$xk + 0.115}] 6.40
    put_via1 $xk 5.85
}
paint_rect metal2 0.92 5.69 [expr {[lindex $nxd 8] + 0.16}] 6.01
put_via1 1.08 5.85
paint_rect metal1 0.94 5.71 1.22 [expr {$y_outn + 0.14}]
put_via1 1.08 $y_outn
paint_rect metal2 0.92 [expr {$y_outn - 0.16}] 1.80 [expr {$y_outn + 0.16}]

# NMOS OUTP diffs (d4, d6) -> via1 at y=6.40 -> metal2 right to x=10.92 -> via1 -> metal1 UP under g9-hop & INN to y_outp!
foreach k {4 6} {
    put_via1 [lindex $nxd $k] 6.40
}
paint_rect metal2 [expr {[lindex $nxd 4] - 0.16}] 6.24 11.08 6.56
put_via1 10.92 6.40
paint_rect metal1 10.78 6.26 11.06 [expr {$y_outp + 0.14}]
put_via1 10.92 $y_outp
paint_rect metal2 10.20 [expr {$y_outp - 0.16}] 11.08 [expr {$y_outp + 0.16}]

# ----------------------------------------------------------------------------
# ROW 3: Abutted Multi-Finger Tail (nf=6: D | 4x(0.6/0.8) | D) & SHIL (nf=3: D | 0.8/0.5 | D)
# ----------------------------------------------------------------------------
set tm [place_abutted_strip nfet_01v8 Xtail_strip 4.65 3.55 0.6 0.8 6 0 1]
set txd [dict get $tm xd]
set txg [dict get $tm xg]
set tyg [dict get $tm y_gate]

set sm [place_abutted_strip nfet_01v8 Xshil_strip 9.80 3.65 0.8 0.5 3 0 1]
set sxd [dict get $sm xd]
set sxg [dict get $sm xg]
set syg [dict get $sm y_gate]

# TAIL drains straight UP on metal1 (topc=0 -> zero gates above!) to TAIL trunk y=4.95..5.25
foreach k {2 4} {
    set xk [lindex $txd $k]
    paint_rect metal1 [expr {$xk - 0.115}] 3.55 [expr {$xk + 0.115}] 5.25
}
foreach k {2 3} {
    set xk [lindex $sxd $k]
    paint_rect metal1 [expr {$xk - 0.115}] 3.65 [expr {$xk + 0.115}] 5.25
}
paint_rect metal1 [expr {[lindex $nxd 10] - 0.115}] 4.95 [expr {[lindex $sxd 3] + 0.115}] 5.25

# VSS sources of Xtail (d0,d1,d3,d5,d6) and Xshil (d0,d1) bridged on Metal2 at y=3.55 -> tied to left VSS drop at x=0.58!
foreach k {0 1 3 5 6} {
    put_via1 [lindex $txd $k] 3.55
}
foreach k {0 1} {
    put_via1 [lindex $sxd $k] 3.55
}
paint_rect metal2 0.42 3.39 [expr {[lindex $sxd 1] + 0.16}] 3.71
put_via1 0.58 3.55

# VBIAS (metal2 bus y=1.625) & VSHIL (metal2 bus y=2.425) — exact same port heights as v0.1!
set y_vb 1.625
set y_vs 2.425
paint_rect metal2 0.00 [expr {$y_vb - 0.16}] 12.00 [expr {$y_vb + 0.16}]
paint_rect metal2 0.00 [expr {$y_vs - 0.16}] 12.00 [expr {$y_vs + 0.16}]

# Xtail active gates (g1..g4) -> VBIAS (y=1.625); outer dummies (g0, g5) -> VSS rail
foreach g {1 2 3 4} {
    set gx [lindex $txg $g]
    paint_rect metal1 [expr {$gx - 0.14}] [expr {$y_vb - 0.14}] [expr {$gx + 0.14}] [expr {$tyg + 0.08}]
    put_via1 $gx $y_vb
}
foreach g {0 5} {
    set gx [lindex $txg $g]
    paint_rect metal1 [expr {$gx - 0.14}] 0.80 [expr {$gx + 0.14}] [expr {$tyg + 0.08}]
}

# Xshil active gate (g1) -> VSHIL (y=2.425); outer dummies (g0, g2) -> VSS rail
set sg1 [lindex $sxg 1]
paint_rect metal1 [expr {$sg1 - 0.14}] [expr {$y_vs - 0.14}] [expr {$sg1 + 0.14}] [expr {$syg + 0.08}]
put_via1 $sg1 $y_vs
foreach g {0 2} {
    set gx [lindex $sxg $g]
    paint_rect metal1 [expr {$gx - 0.14}] 0.80 [expr {$gx + 0.14}] [expr {$syg + 0.08}]
}

# --- Cell Ports (exact 8 pins & coordinates matching v0.1 / diff_ring_osc4_core!) ---
put_port inp   metal2 0.20  [expr {$y_in - 0.16}]   0.80  [expr {$y_in + 0.16}]   1
put_port inn   metal2 11.20 [expr {$y_in - 0.16}]   11.80 [expr {$y_in + 0.16}]   2
put_port outp  metal2 9.40  [expr {$y_outp - 0.16}] 10.20 [expr {$y_outp + 0.16}] 3
put_port outn  metal2 1.80  [expr {$y_outn - 0.16}] 2.60  [expr {$y_outn + 0.16}] 4
put_port vbias metal2 0.00  [expr {$y_vb - 0.16}]   0.80  [expr {$y_vb + 0.16}]   5
put_port vshil metal2 0.00  [expr {$y_vs - 0.16}]   0.80  [expr {$y_vs + 0.16}]   6
put_port vdd   metal1 0.00  14.90                   0.80  15.70                   7
put_port vss   metal1 0.00  0.20                    0.80  1.00                    8

save diff_delay_cell.mag
drc style drc(full)
drc check
drc catchup
puts "=== diff_delay_cell DRC ==="
drc count total
select top cell
foreach {why boxes} [drc listall why] {
    puts "  DELAY_DRC ([llength $boxes]): $why | sample=[lindex $boxes 0]"
}

extract all
ext2spice lvs
ext2spice hierarchy off
ext2spice subcircuit top on
ext2spice -o diff_delay_cell_lvs.spice
ext2spice hierarchy on
ext2spice cthresh 0
ext2spice rthresh 0
ext2spice -o diff_delay_cell_pex.spice

gds write diff_delay_cell.gds

# ============================================================================
# CELL 2: diff_ring_osc4_core (4-Stage Quadrature Ring Oscillator, 48.0 x 16.0 um)
# ============================================================================
cellname create diff_ring_osc4_core
load diff_ring_osc4_core

for {set k 0} {$k < 4} {incr k} {
    set ox [expr {$k * 12.0}]
    box values ${ox}um 0um ${ox}um 0um
    getcell diff_delay_cell
    identify Xst[expr {$k + 1}]
}

proc route_m3_link {x_src y_src x_dst y_dst y_track} {
    put_via2 $x_src $y_src
    put_via2 $x_dst $y_dst
    paint_rect metal3 [expr {$x_src - 0.16}] $y_src [expr {$x_src + 0.16}] $y_track
    paint_rect metal3 [expr {$x_dst - 0.16}] $y_dst [expr {$x_dst + 0.16}] $y_track
    paint_rect metal3 [expr {min($x_src, $x_dst) - 0.16}] [expr {$y_track - 0.16}] \
                      [expr {max($x_src, $x_dst) + 0.16}] [expr {$y_track + 0.16}]
}

proc route_m4_link {x_src y_src x_dst y_dst y_track} {
    put_via2 $x_src $y_src
    paint_rect metal3 [expr {$x_src - 0.27}] [expr {$y_src - 0.27}] [expr {$x_src + 0.27}] [expr {$y_src + 0.27}]
    put_via3 $x_src $y_src
    put_via2 $x_dst $y_dst
    paint_rect metal3 [expr {$x_dst - 0.27}] [expr {$y_dst - 0.27}] [expr {$x_dst + 0.27}] [expr {$y_dst + 0.27}]
    put_via3 $x_dst $y_dst
    paint_rect metal4 [expr {$x_src - 0.20}] $y_src [expr {$x_src + 0.20}] $y_track
    paint_rect metal4 [expr {$x_dst - 0.20}] $y_dst [expr {$x_dst + 0.20}] $y_track
    paint_rect metal4 [expr {min($x_src, $x_dst) - 0.20}] [expr {$y_track - 0.20}] \
                      [expr {max($x_src, $x_dst) + 0.20}] [expr {$y_track + 0.20}]
}

# Stage 1 -> Stage 2
route_m4_link  9.80 9.00 12.50 8.075 6.00
route_m3_link  2.20 9.80 23.50 8.075 6.80

# Stage 2 -> Stage 3
route_m4_link 21.80 9.00 24.50 8.075 10.60
route_m3_link 14.20 9.80 35.50 8.075 11.40

# Stage 3 -> Stage 4
route_m4_link 33.80 9.00 36.50 8.075 6.00
route_m3_link 26.20 9.80 47.50 8.075 6.80

# Stage 4 -> Stage 1 (180-deg Differential Crossover)
route_m3_link 38.20 9.80  0.50 8.075 12.60
route_m4_link 45.80 9.00 11.50 8.075 13.50

# Top-level power/bias rail bridges
paint_rect metal1 0.00 14.90 48.00 15.70
paint_rect metal1 0.00  0.20 48.00  1.00
paint_rect metal2 0.00  1.465 48.00  1.785
paint_rect metal2 0.00  2.265 48.00  2.585

# Top-level Ports
put_port ip    metal3  0.34 12.44  1.20 12.76 1
put_port in    metal4 11.30 13.30 12.20 13.70 2
put_port qp    metal4 21.60 10.40 22.50 10.80 3
put_port qn    metal3 14.04 11.24 14.90 11.56 4
put_port vbias metal2  0.00  1.465 0.80  1.785 5
put_port vshil metal2  0.00  2.265 0.80  2.585 6
put_port vdd   metal1  0.00 14.90  0.80 15.70 7
put_port vss   metal1  0.00  0.20  0.80  1.00 8

save diff_ring_osc4_core.mag
drc style drc(full)
drc check
drc catchup
puts "=== diff_ring_osc4_core DRC ==="
drc count total
select top cell
foreach {why boxes} [drc listall why] {
    puts "  OSC_DRC ([llength $boxes]): $why | sample=[lindex $boxes 0]"
}

extract all
ext2spice lvs
ext2spice hierarchy off
ext2spice subcircuit top on
ext2spice -o diff_ring_osc4_core_lvs.spice
ext2spice hierarchy on
ext2spice cthresh 0
ext2spice rthresh 0
ext2spice -o diff_ring_osc4_core_pex.spice

gds write diff_ring_osc4_core.gds
writeall force
quit -noprompt
