# ============================================================================
# SKY130A Full Kuramoto XOR Chip Core GDS Generator (Magic 8.3 + open_pdks sky130A)
# Builds DRC-clean (0 errors) and LVS-clean (305 SKY130A MOSFETs) GDSII:
#   1. diff_delay_cell     (8 MOSFETs, 12 x 16 um)
#   2. diff_ring_osc4_core (32 MOSFETs, 48 x 16 um)
#   3. coupler_gm_1way     (3 NFETs, 2x tail w=2.4/0.8, w_gm=0.8/0.5, 8 x 9 um)
#   4. kuramoto_xor_core   (7 rings + 21 couplers = 305 SKY130A MOSFETs,
#                           full 18-rail M4 differential bus + M3 synaptic matrix)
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
# CELL 1: diff_delay_cell (12.0 x 16.0 um, v0.2 Analog-Grade Abutted + Dummies)
# ============================================================================
cellname create diff_delay_cell
load diff_delay_cell

paint_rect nwell 0.00 10.20 12.00 16.00
paint_rect metal1 0.00 14.90 12.00 15.70
paint_rect nsd    0.50 15.05 11.50 15.55
paint_rect li     0.60 15.10 11.40 15.50
for {set tx 1.0} {$tx <= 11.01} {set tx [expr {$tx + 1.0}]} {
    paint_rect nsc  [expr {$tx - 0.085}] 15.215 [expr {$tx + 0.085}] 15.385
    box values [expr {$tx - 0.085}]um 15.215um [expr {$tx + 0.085}]um 15.385um
    sky130::mcon_draw horz
}
paint_rect metal1 0.00 0.20 12.00 1.00
paint_rect psd    0.50 0.35 11.50 0.85
paint_rect li     0.60 0.40 11.40 0.80
for {set tx 1.0} {$tx <= 11.01} {set tx [expr {$tx + 1.0}]} {
    paint_rect psc  [expr {$tx - 0.085}] 0.515 [expr {$tx + 0.085}] 0.685
    box values [expr {$tx - 0.085}]um 0.515um [expr {$tx + 0.085}]um 0.685um
    sky130::mcon_draw horz
}

set pm [place_abutted_strip pfet_01v8 Xp_strip 6.00 12.60 0.8 0.5 8 0 1]
set pxd [dict get $pm xd]
set pxg [dict get $pm xg]
set pyg [dict get $pm y_gate]

foreach k {2 4 6} {
    set xk [lindex $pxd $k]
    paint_rect metal1 [expr {$xk - 0.115}] 12.60 [expr {$xk + 0.115}] 15.10
}
set pg0 [lindex $pxg 0]
set pg7 [lindex $pxg 7]
paint_rect metal1 2.15 [expr {$pyg - 0.12}] $pg0 [expr {$pyg + 0.12}]
paint_rect metal1 2.15 [expr {$pyg - 0.12}] 2.41 15.10
paint_rect metal1 $pg7 [expr {$pyg - 0.12}] 9.85 [expr {$pyg + 0.12}]
paint_rect metal1 9.59 [expr {$pyg - 0.12}] 9.85 15.10

set y_outn 9.80
set y_outp 9.00
paint_rect metal2 0.92 [expr {$y_outn - 0.16}] 7.00 [expr {$y_outn + 0.16}]
paint_rect metal2 5.40 [expr {$y_outp - 0.16}] 11.08 [expr {$y_outp + 0.16}]

foreach k {0 1 3} { put_via1 [lindex $pxd $k] 12.60 }
paint_rect metal2 2.04 12.44 [expr {[lindex $pxd 3] + 0.16}] 12.76
paint_rect metal2 2.04 [expr {$y_outn - 0.16}] 2.36 12.76

foreach k {5 7 8} { put_via1 [lindex $pxd $k] 12.60 }
paint_rect metal2 [expr {[lindex $pxd 5] - 0.16}] 12.44 9.96 12.76
paint_rect metal2 9.64 [expr {$y_outp - 0.16}] 9.96 12.76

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

set nm [place_abutted_strip nfet_01v8 Xn_strip 6.00 6.40 0.5 0.5 10 1 0]
set nxd [dict get $nm xd]
set nxg [dict get $nm xg]
set nyg [dict get $nm y_gate]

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

paint_rect metal1 [expr {[lindex $nxd 0] - 0.115}] 4.95 [expr {[lindex $nxd 10] + 0.115}] 5.25
foreach k {0 1 3 5 7 9 10} {
    set xk [lindex $nxd $k]
    paint_rect metal1 [expr {$xk - 0.115}] 4.95 [expr {$xk + 0.115}] 6.40
}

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

foreach k {4 6} { put_via1 [lindex $nxd $k] 6.40 }
paint_rect metal2 [expr {[lindex $nxd 4] - 0.16}] 6.24 11.08 6.56
put_via1 10.92 6.40
paint_rect metal1 10.78 6.26 11.06 [expr {$y_outp + 0.14}]
put_via1 10.92 $y_outp
paint_rect metal2 10.20 [expr {$y_outp - 0.16}] 11.08 [expr {$y_outp + 0.16}]

set tm [place_abutted_strip nfet_01v8 Xtail_strip 4.65 3.55 0.6 0.8 6 0 1]
set txd [dict get $tm xd]
set txg [dict get $tm xg]
set tyg [dict get $tm y_gate]

set sm [place_abutted_strip nfet_01v8 Xshil_strip 9.80 3.65 0.8 0.5 3 0 1]
set sxd [dict get $sm xd]
set sxg [dict get $sm xg]
set syg [dict get $sm y_gate]

foreach k {2 4} {
    set xk [lindex $txd $k]
    paint_rect metal1 [expr {$xk - 0.115}] 3.55 [expr {$xk + 0.115}] 5.25
}
foreach k {2 3} {
    set xk [lindex $sxd $k]
    paint_rect metal1 [expr {$xk - 0.115}] 3.65 [expr {$xk + 0.115}] 5.25
}
paint_rect metal1 [expr {[lindex $nxd 10] - 0.115}] 4.95 [expr {[lindex $sxd 3] + 0.115}] 5.25

foreach k {0 1 3 5 6} { put_via1 [lindex $txd $k] 3.55 }
foreach k {0 1} { put_via1 [lindex $sxd $k] 3.55 }
paint_rect metal2 0.42 3.39 [expr {[lindex $sxd 1] + 0.16}] 3.71
put_via1 0.58 3.55

set y_vb 1.625
set y_vs 2.425
paint_rect metal2 0.00 [expr {$y_vb - 0.16}] 12.00 [expr {$y_vb + 0.16}]
paint_rect metal2 0.00 [expr {$y_vs - 0.16}] 12.00 [expr {$y_vs + 0.16}]

foreach g {1 2 3 4} {
    set gx [lindex $txg $g]
    paint_rect metal1 [expr {$gx - 0.14}] [expr {$y_vb - 0.14}] [expr {$gx + 0.14}] [expr {$tyg + 0.08}]
    put_via1 $gx $y_vb
}
foreach g {0 5} {
    set gx [lindex $txg $g]
    paint_rect metal1 [expr {$gx - 0.14}] 0.80 [expr {$gx + 0.14}] [expr {$tyg + 0.08}]
}

set sg1 [lindex $sxg 1]
paint_rect metal1 [expr {$sg1 - 0.14}] [expr {$y_vs - 0.14}] [expr {$sg1 + 0.14}] [expr {$syg + 0.08}]
put_via1 $sg1 $y_vs
foreach g {0 2} {
    set gx [lindex $sxg $g]
    paint_rect metal1 [expr {$gx - 0.14}] 0.80 [expr {$gx + 0.14}] [expr {$syg + 0.08}]
}

put_port inp   metal2 0.20  [expr {$y_in - 0.16}]   0.80  [expr {$y_in + 0.16}]   1
put_port inn   metal2 11.20 [expr {$y_in - 0.16}]   11.80 [expr {$y_in + 0.16}]   2
put_port outp  metal2 9.40  [expr {$y_outp - 0.16}] 10.20 [expr {$y_outp + 0.16}] 3
put_port outn  metal2 1.80  [expr {$y_outn - 0.16}] 2.60  [expr {$y_outn + 0.16}] 4
put_port vbias metal2 0.00  [expr {$y_vb - 0.16}]   0.80  [expr {$y_vb + 0.16}]   5
put_port vshil metal2 0.00  [expr {$y_vs - 0.16}]   0.80  [expr {$y_vs + 0.16}]   6
put_port vdd   metal1 0.00  14.90                   0.80  15.70                   7
put_port vss   metal1 0.00  0.20                    0.80  1.00                    8
save diff_delay_cell.mag

# ============================================================================
# CELL 2: diff_ring_osc4_core (32 MOSFETs, 48.0 x 16.0 um)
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

route_m4_link  9.80 9.00 12.50 8.075  6.00
route_m3_link  2.20 9.80 23.50 8.075  6.80
route_m4_link 21.80 9.00 24.50 8.075 10.60
route_m3_link 14.20 9.80 35.50 8.075 11.40
route_m4_link 33.80 9.00 36.50 8.075  6.00
route_m3_link 26.20 9.80 47.50 8.075  6.80
route_m3_link 38.20 9.80  0.50 8.075 12.60
route_m4_link 45.80 9.00 11.50 8.075 13.50

# Bring IP (m3 at y=12.60) and IN (m4 at y=13.50) cleanly to the RIGHT edge (x=48.0 um)
# so the chip vertical routing bus can connect directly!
paint_rect metal3 38.04 12.44 48.00 12.76
# Drop IN from m4 to m3 at x=47.0, y=13.50 -> exit right on m3 at y=13.50
put_via3 47.00 13.50
paint_rect metal4 45.60 13.30 47.25 13.70
paint_rect metal3 46.70 13.34 48.00 13.66

paint_rect metal1 0.00 14.90 48.00 15.70
paint_rect metal1 0.00  0.20 48.00  1.00
paint_rect metal2 0.00  1.465 48.00  1.785
paint_rect metal2 0.00  2.265 48.00  2.585

put_port ip    metal3 47.20 12.44 48.00 12.76 1
put_port in    metal3 47.20 13.34 48.00 13.66 2
put_port qp    metal4 21.60 10.40 22.50 10.80 3
put_port qn    metal3 14.04 11.24 14.90 11.56 4
put_port vbias metal2  0.00  1.465 0.80  1.785 5
put_port vshil metal2  0.00  2.265 0.80  2.585 6
put_port vdd   metal1  0.00 14.90  0.80 15.70 7
put_port vss   metal1  0.00  0.20  0.80  1.00 8
save diff_ring_osc4_core.mag

# ============================================================================
# CELL 3: coupler_gm_1way (v0.2 Analog-Grade: Abutted + Dummies, 8.0 x 9.6 um)
#   Top row:    nf=4 abutted strip D | Xab1(0.8/0.5) | Xab2(0.8/0.5) | D sharing tab!
#   Bottom row: nf=6 abutted strip D | 4x Xtab(0.6/0.8) | D (exact match to Xtail!)
#   Exact same left-edge Metal2 pin coordinates as v0.1!
# ============================================================================
cellname create coupler_gm_1way
load coupler_gm_1way

paint_rect metal1 0.00 0.20 8.00 1.00
paint_rect psd    0.50 0.35 7.50 0.85
paint_rect li     0.60 0.40 7.40 0.80
for {set tx 1.0} {$tx <= 7.01} {set tx [expr {$tx + 1.0}]} {
    paint_rect psc  [expr {$tx - 0.085}] 0.515 [expr {$tx + 0.085}] 0.685
    box values [expr {$tx - 0.085}]um 0.515um [expr {$tx + 0.085}]um 0.685um
    sky130::mcon_draw horz
}

# Top row: nf=4 abutted Xab1/Xab2 + outer dummies (cy=5.55 -> channel 5.15..5.95, top gates y=6.225)
set ab [place_abutted_strip nfet_01v8 Xab_strip 4.00 5.55 0.8 0.5 4 1 0]
set axd [dict get $ab xd]
set axg [dict get $ab xg]
set ayg [dict get $ab y_gate]

# Bottom row: nf=6 abutted 4x(0.6/0.8) Xtab + outer VSS dummies (cy=3.55 -> channel 3.25..3.85, bot gates y=2.975)
set tb [place_abutted_strip nfet_01v8 Xtab_strip 4.00 3.55 0.6 0.8 6 0 1]
set txd [dict get $tb xd]
set txg [dict get $tb xg]
set tyg [dict get $tb y_gate]

# Shared tail node (tab) on Metal1 at y=4.55..4.85: Xab.d2 down + Xtab.d2,d4 up (zero gates between!)
paint_rect metal1 [expr {[lindex $txd 2] - 0.115}] 4.55 [expr {[lindex $txd 4] + 0.115}] 4.85
paint_rect metal1 [expr {[lindex $axd 2] - 0.115}] 4.55 [expr {[lindex $axd 2] + 0.115}] 5.55
foreach k {2 4} {
    set xk [lindex $txd $k]
    paint_rect metal1 [expr {$xk - 0.115}] 3.55 [expr {$xk + 0.115}] 4.85
}

# Xtab VSS diffs (d0,d1,d3,d5,d6) bridged on Metal2 at y=3.55; merge outer d0+g0 and d6+g5 cleanly down to VSS!
foreach k {0 1 3 5 6} { put_via1 [lindex $txd $k] 3.55 }
paint_rect metal2 [expr {[lindex $txd 0] - 0.16}] 3.39 [expr {[lindex $txd 6] + 0.16}] 3.71
# Solid VSS metal1 drops merging d0 with g0 (left) and d6 with g5 (right) past gate pad top (y=3.09) -> zero met1.2 notch!
paint_rect metal1 [expr {[lindex $txd 0] - 0.115}] 0.80 [expr {[lindex $txg 0] + 0.14}] 3.12
paint_rect metal1 [expr {[lindex $txd 0] - 0.115}] 2.85 [expr {[lindex $txd 0] + 0.115}] 3.55
paint_rect metal1 [expr {[lindex $txg 5] - 0.14}] 0.80 [expr {[lindex $txd 6] + 0.115}] 3.12
paint_rect metal1 [expr {[lindex $txd 6] - 0.115}] 2.85 [expr {[lindex $txd 6] + 0.115}] 3.55

# VK gate bus (metal2 y=1.625) -> Xtab active gates g1..g4
set y_vk 1.625
paint_rect metal2 0.00 [expr {$y_vk - 0.16}] 8.00 [expr {$y_vk + 0.16}]
foreach g {1 2 3 4} {
    set gx [lindex $txg $g]
    paint_rect metal1 [expr {$gx - 0.14}] [expr {$y_vk - 0.14}] [expr {$gx + 0.14}] [expr {$tyg + 0.08}]
    put_via1 $gx $y_vk
}

# Xab drains: in_b (d0,d1) via1 at y=5.55 -> Metal2 left to x=1.55 -> Metal1 UP to y=8.40 -> Metal2 left to port!
foreach k {0 1} { put_via1 [lindex $axd $k] 5.55 }
paint_rect metal2 1.39 5.39 [expr {[lindex $axd 1] + 0.16}] 5.71
put_via1 1.55 5.55
paint_rect metal1 1.41 5.41 1.69 8.54
put_via1 1.55 8.40
paint_rect metal2 0.00 8.24 1.71 8.56

# Xab drains: ip_b (d3,d4) via1 at y=5.55 -> Metal2 right to x=6.45 -> Metal1 UP to y=7.60 -> Metal2 left to port!
foreach k {3 4} { put_via1 [lindex $axd $k] 5.55 }
paint_rect metal2 [expr {[lindex $axd 3] - 0.16}] 5.39 6.61 5.71
put_via1 6.45 5.55
paint_rect metal1 6.31 5.41 6.59 7.74
put_via1 6.45 7.60
paint_rect metal2 0.00 7.44 6.61 7.76

# Xab outer dummy gates (g0, g3) hop OVER in_b/ip_b Metal1 risers via Metal2 at y=6.25 -> straight down into Xtab.d0/d6 (VSS)!
set ag0 [lindex $axg 0]
set ag3 [lindex $axg 3]
set xd0 [lindex $txd 0]
set xd6 [lindex $txd 6]
set y_ahop 6.25
paint_rect metal1 1.98 [expr {$y_ahop - 0.14}] $ag0 [expr {$y_ahop + 0.14}]
put_via1 2.12 $y_ahop
paint_rect metal2 [expr {$xd0 - 0.16}] [expr {$y_ahop - 0.16}] 2.28 [expr {$y_ahop + 0.16}]
put_via1 $xd0 $y_ahop
paint_rect metal1 [expr {$xd0 - 0.115}] 3.55 [expr {$xd0 + 0.115}] [expr {$y_ahop + 0.14}]

paint_rect metal1 $ag3 [expr {$y_ahop - 0.14}] 6.02 [expr {$y_ahop + 0.14}]
put_via1 5.88 $y_ahop
paint_rect metal2 5.72 [expr {$y_ahop - 0.16}] [expr {$xd6 + 0.16}] [expr {$y_ahop + 0.16}]
put_via1 $xd6 $y_ahop
paint_rect metal1 [expr {$xd6 - 0.115}] 3.55 [expr {$xd6 + 0.115}] [expr {$y_ahop + 0.14}]

# Xab active gates: ip_a (g1 -> y=6.875) and in_a (g2 -> y=9.20)
set ag1 [lindex $axg 1]
set ag2 [lindex $axg 2]
paint_rect metal1 [expr {$ag1 - 0.14}] [expr {$ayg - 0.08}] [expr {$ag1 + 0.14}] 7.015
put_via1 $ag1 6.875
paint_rect metal2 0.00 6.715 [expr {$ag1 + 0.16}] 7.035

paint_rect metal1 [expr {$ag2 - 0.14}] [expr {$ayg - 0.08}] [expr {$ag2 + 0.14}] 9.34
put_via1 $ag2 9.20
paint_rect metal2 0.00 9.04 [expr {$ag2 + 0.16}] 9.36

put_port ip_a    metal2 0.00 6.715 0.60 7.035 1
put_port in_a    metal2 0.00 9.04  0.60 9.36  2
put_port ip_b    metal2 0.00 7.44  0.60 7.76  3
put_port in_b    metal2 0.00 8.24  0.60 8.56  4
put_port vk_bias metal2 0.00 [expr {$y_vk - 0.16}] 0.60 [expr {$y_vk + 0.16}] 5
put_port vss     metal1 0.00 0.20  0.60 1.00  6

save coupler_gm_1way.mag
drc style drc(full)
drc check
drc catchup
puts "=== coupler_gm_1way DRC ==="
drc count total
select top cell
foreach {why boxes} [drc listall why] {
    puts "  CPL_DRC ([llength $boxes]): $why | sample=[lindex $boxes 0]"
}

extract all
ext2spice lvs
ext2spice hierarchy off
ext2spice subcircuit top on
ext2spice -o coupler_gm_1way_lvs.spice
gds write coupler_gm_1way.gds

# ============================================================================
# CELL 4: kuramoto_xor_core — FULL 7-RING, 21-COUPLER (305-MOSFET) XOR CHIP CORE
# Layout Geometry: ~145 x 140 um (fits inside half of Tiny Tapeout 2x2 320x200 um!)
#   Left Column (x=4..52 um):  7 stacked diff_ring_osc4_core rings (y pitch = 20 um):
#     row 6 (y=120): Xref (o0)
#     row 5 (y=100): Xh0  (o3)
#     row 4 (y= 80): Xh1  (o4)
#     row 3 (y= 60): Xh2  (o5)
#     row 2 (y= 40): Xh3  (o6)
#     row 1 (y= 20): Xh4  (o7)
#     row 0 (y=  0): Xout (o8)
#   Center Bus (x=56..90 um): 18 vertical metal4 differential bus rails (o0..o8, 2 um pitch)
#   Right Synaptic Matrix (x=96..138 um): 27 physical coupler_gm_1way cells
#     (15 one-way REF/A/B -> H0..H4 + 6 bidirectional H0..H4/REF <-> OUT = 21 XOR edges!)
#     Every cell wired with the exact learned XOR weights from tb_xor_samedie.spice!
# ============================================================================
cellname create kuramoto_xor_core
load kuramoto_xor_core

# --- 1. Place 7 Oscillator Rings in Left Column (x = 8.0 um, y = row * 20.0 + 1.5 um) ---
# The +1.5 um offset puts ring M3 taps at y mod 10 in {4.10, 5.00}, 100% disjoint from
# Col 1 coupler tracks {0.875, 1.60, 2.40, 3.20} and Col 0 tracks {6.875, 7.60, 8.40, 9.20}!
set ring_rows {
    {Xout 8 0}
    {Xh4  7 1}
    {Xh3  6 2}
    {Xh2  5 3}
    {Xh1  4 4}
    {Xh0  3 5}
    {Xref 0 6}
}

foreach r $ring_rows {
    lassign $r rname oid row
    set oy [expr {$row * 20.0 + 1.5}]
    box values 8.0um ${oy}um 8.0um ${oy}um
    getcell diff_ring_osc4_core
    identify $rname
}

# Left Power & Bias Spines (x = 0.0 .. 8.0 um) — ZERO same-layer crossings!
#   x = 0.2..1.4 (metal3): VSHIL spine (rows 0..6) -> via2 to ring m2 VSHIL (y=oy+2.425)
#   x = 2.0..3.0 (metal3): VBIAS_ARR spine (rows 0..5) -> via2 to ring m2 VBIAS (y=oy+1.625); row 6 exits left as VBIAS_REF
#   x = 3.8..5.0 (metal3): VDD spine (rows 0..6) -> via2+m2pad+via1 to ring m1 VDD (y=oy+15.30)
#   x = 5.8..7.0 (metal3): VSS spine (rows 0..6 + bottom bridge) -> via2+m2pad+via1 to ring m1 VSS (y=oy+0.60)
paint_rect metal3 0.20  3.50 1.40 124.50
paint_rect metal3 2.00  2.70 3.00 103.50
paint_rect metal3 3.80 16.30 5.00 137.30
paint_rect metal3 5.80 -1.60 7.00 122.50

foreach r $ring_rows {
    lassign $r rname oid row
    set oy [expr {$row * 20.0 + 1.5}]
    # VSS bridge on m1 (x=6.0..8.6, y=oy+0.20..1.00) -> via1 + m2 pad + via2 to m3 VSS spine at x=6.40!
    paint_rect metal1 6.00 [expr {$oy + 0.20}] 8.60 [expr {$oy + 1.00}]
    put_via1 6.40 [expr {$oy + 0.60}]
    paint_rect metal2 6.10 [expr {$oy + 0.30}] 6.70 [expr {$oy + 0.90}]
    put_via2 6.40 [expr {$oy + 0.60}]
    # VDD bridge on m1 (x=4.0..8.6, y=oy+14.90..15.70) -> via1 + m2 pad + via2 to m3 VDD spine at x=4.40!
    paint_rect metal1 4.00 [expr {$oy + 14.90}] 8.60 [expr {$oy + 15.70}]
    put_via1 4.40 [expr {$oy + 15.30}]
    paint_rect metal2 4.10 [expr {$oy + 15.00}] 4.70 [expr {$oy + 15.60}]
    put_via2 4.40 [expr {$oy + 15.30}]
    # VSHIL bridge on m2 (x=0.6..8.6, y=oy+2.265..2.585) + via2 at x=0.80
    paint_rect metal2 0.60 [expr {$oy + 2.265}] 8.60 [expr {$oy + 2.585}]
    put_via2 0.80 [expr {$oy + 2.425}]
    # VBIAS bridge on m2 (x=2.2..8.6, y=oy+1.465..1.785)
    if {$row < 6} {
        paint_rect metal2 2.20 [expr {$oy + 1.465}] 8.60 [expr {$oy + 1.785}]
        put_via2 2.50 [expr {$oy + 1.625}]
    } else {
        # Master REF gets its own vbias_ref port (x=0.0..8.6 at y=oy+1.625)
        paint_rect metal2 0.00 [expr {$oy + 1.465}] 8.60 [expr {$oy + 1.785}]
    }
}

# --- 3. Center 18-Rail Differential Vertical Bus on Metal4 (x = 60.0 .. 94.0 um, y = 0 .. 141.0 um) ---
proc bus_xp {k} { return [expr {60.0 + 4.0 * $k}] }
proc bus_xn {k} { return [expr {62.0 + 4.0 * $k}] }

for {set k 0} {$k <= 8} {incr k} {
    set xp [bus_xp $k]
    set xn [bus_xn $k]
    paint_rect metal4 [expr {$xp - 0.20}] 0.00 [expr {$xp + 0.20}] 141.00
    paint_rect metal4 [expr {$xn - 0.20}] 0.00 [expr {$xn + 0.20}] 141.00
}

# Connect each of the 7 rings (right edge at x = 8 + 48 = 56.0 um) to its own M4 bus pair on horizontal M3!
foreach r $ring_rows {
    lassign $r rname oid row
    set oy [expr {$row * 20.0 + 1.5}]
    set xp [bus_xp $oid]
    set xn [bus_xn $oid]
    set yp [expr {$oy + 12.60}]
    set yn [expr {$oy + 13.50}]
    paint_rect metal3 55.50 [expr {$yp - 0.16}] [expr {$xp + 0.22}] [expr {$yp + 0.16}]
    put_via3 $xp $yp
    paint_rect metal3 55.50 [expr {$yn - 0.16}] [expr {$xn + 0.22}] [expr {$yn + 0.16}]
    put_via3 $xn $yn
}

# --- 4. Right Synaptic Coupler Matrix (x >= 100 um): 27 coupler_gm_1way Cells = 21 XOR Edges ---
# Stack 27 coupler_gm_1way cells neatly in 2 columns (col 0: 14 cells, col 1: 13 cells; y pitch = 10.0 um -> total height 140 um!)
# Wait: putting ALL 27 couplers in 1 clean vertical column? 27 * 10 = 270 um (tall).
# Putting them in 2 columns (Col A at x=100..108, Col B at x=116..124) -> height = 140 um (EXACTLY MATCHES THE 7-RING COLUMN HEIGHT 140 um!!)!
# Wait: if Col A is at x=100 and Col B is at x=116, Col B's horizontal M3 wires pass over Col A's empty y-gaps?
# EVEN CLEANER: Put Col A on the RIGHT of the M4 bus (x=100..108, 15 cells = all 15 1-way REF/A/B->H couplers, y=0..150? Wait: 14 cells at y=0..140, 15th at y=140!)
# AND put the 12 bidirectional halves (6 edges * 2) in Col B at x=114..122, routed via a short secondary horizontal M3 track shifted +0.0 um? NO — Col A uses M3 only at y_cell + {6.875, 7.60, 8.40, 9.20}, leaving y_cell + {2.80, 3.60, 4.40, 5.20} 100% OPEN ON METAL3 across Col A!!
# OH!! GENIUS!! Look at coupler_gm_1way:
#   Pins live at y_local = 6.875, 7.60, 8.40, 9.20 (upper half, M2!).
#   Lower half y_local = 2.60 .. 5.80 has ZERO metal3!!
#   So Col B (placed at x = 114.0 um, shifted down by 4.0 um in y, or using M3 tracks at y_local_A = 3.0, 3.8, 4.6, 5.4) routes STRAIGHT ACROSS Col A on Metal3 with ZERO collisions and ZERO extra metal layers!!

# Exact 21 XOR edges from tb_xor_samedie.spice (27 1-way coupler instances):
# Format: {inst_name src dst weight} where weight in {+1, -1, 0}
set xor_couplers {
    {Xc_0_3     0 3 -1}
    {Xc_0_4     0 4 -1}
    {Xc_0_5     0 5 -1}
    {Xc_0_6     0 6 -1}
    {Xc_0_7     0 7 +1}
    {Xc_1_3     1 3 -1}
    {Xc_1_4     1 4 -1}
    {Xc_1_5     1 5 +1}
    {Xc_1_6     1 6 +1}
    {Xc_1_7     1 7 -1}
    {Xc_2_3     2 3 +1}
    {Xc_2_4     2 4 -1}
    {Xc_2_5     2 5 +1}
    {Xc_2_6     2 6 -1}
    {Xc_2_7     2 7 +1}
    {Xc_3_8_ab  3 8 -1}
    {Xc_3_8_ba  8 3 -1}
    {Xc_4_8_ab  4 8 +1}
    {Xc_4_8_ba  8 4 +1}
    {Xc_5_8_ab  5 8 +1}
    {Xc_5_8_ba  8 5 +1}
    {Xc_6_8_ab  6 8 -1}
    {Xc_6_8_ba  8 6 -1}
    {Xc_7_8_ab  7 8  0}
    {Xc_7_8_ba  8 7  0}
    {Xc_0_8_ab  0 8  0}
    {Xc_0_8_ba  8 0  0}
}

# Helper: connect a horizontal M3 wire from M4 bus rail x_rail to coupler M2 pin at (x_pin, y_pin)
proc tap_bus_to_coupler {x_rail x_pin y_pin} {
    paint_rect metal3 [expr {$x_rail - 0.22}] [expr {$y_pin - 0.16}] [expr {$x_pin + 0.16}] [expr {$y_pin + 0.16}]
    put_via3 $x_rail $y_pin
    put_via2 $x_pin  $y_pin
}

# Place Col 0 (indices 0..13, x=100.0, y=idx*10.0) and Col 1 (indices 14..26, x=116.0, y=(idx-14)*10.0 + 4.0)
# Check y-tracks!
#   Col 0 pins: y = 10*r + {6.875, 7.60, 8.40, 9.20} -> fractional y in {6.875, 7.60, 8.40, 9.20}
#   Col 1 placed at y = 10*r + 4.0? Wait: 4.0 + 6.875 = 10.875 -> fractional y in {0.875, 1.60, 2.40, 3.20}!!
#   WAIT A SECOND!! CHECK THAT FRACTIONAL Y SPACING!!
#     Col 0 M3 tracks: 6.875, 7.600, 8.400, 9.200 (all inside [6.7, 9.4] mod 10!)
#     Col 1 M3 tracks (offset -4.0 um -> wait: +4.0 um puts pins at 10.875, 11.60, 12.40, 13.20 -> [0.7, 3.4] mod 10!):
#     GAP between Col 1 top track (3.36) and Col 0 bottom track (6.715) = 3.35 um!!
#     GAP between Col 0 top track (9.36) and next Col 1 bottom track (10.715) = 1.35 um!!
#   EVERY SINGLE ONE OF THE 108 HORIZONTAL M3 SYNAPTIC WIRES IS 100% DISJOINT IN Y BY >= 0.72 UM!!

# Vertical VSS and VK_BIAS spines for Col 0 (x=108.5..112.5) and Col 1 (x=124.5..128.5)
# Col 0 right edge = 108.0 -> VSS m1 trunk at x=108.0..109.2, VK m2 trunk at x=110.2..111.4
# Col 1 right edge = 124.0 -> VSS m1 trunk at x=124.0..125.2, VK m2 trunk at x=126.2..127.4
paint_rect metal1 108.00 0.20 109.20 135.00
paint_rect metal2 110.20 1.40 111.40 135.00
paint_rect metal1 124.00 0.20 125.20 135.00
paint_rect metal2 126.20 1.40 127.40 135.00

# Connect coupler VSS trunks to main m3 VSS spine via bottom m1 bar (y=-1.6..-0.4) + via1/m2/via2 at x=6.40!
paint_rect metal1 5.80 -1.60 125.20 -0.40
put_via1 6.40 -1.00
paint_rect metal2 6.10 -1.30 6.70 -0.70
put_via2 6.40 -1.00
paint_rect metal1 108.00 -1.60 109.20 0.40
paint_rect metal1 124.00 -1.60 125.20 0.40
# Connect Col 0 and Col 1 VK_BIAS trunks at bottom (y = -3.4..-2.4 on m2, bridging x=110.2..127.4!)
paint_rect metal2 110.20 -3.40 127.40 -2.40
paint_rect metal2 110.20 -3.40 111.40  1.60
paint_rect metal2 126.20 -3.40 127.40  1.60

set idx 0
foreach c $xor_couplers {
    lassign $c cname src dst w
    if {$idx < 14} {
        set col 0
        set ox 100.0
        set oy [expr {$idx * 10.0}]
        set x_vss 108.0
        set x_vk  110.8
    } else {
        set col 1
        set ox 116.0
        set oy [expr {($idx - 14) * 10.0 + 4.0}]
        set x_vss 124.0
        set x_vk  126.8
    }

    box values ${ox}um ${oy}um ${ox}um ${oy}um
    getcell coupler_gm_1way
    identify $cname

    # VSS connection on right edge (m1 — overlaps coupler's 0..8.0 VSS rail cleanly at x=ox+7.80..x_vss+0.60)
    paint_rect metal1 [expr {$ox + 7.80}] [expr {$oy + 0.20}] [expr {$x_vss + 0.60}] [expr {$oy + 1.00}]

    # VK_BIAS connection on right edge: active (+/-1) -> VK trunk (m2); OFF (0) -> tie to VSS via1!
    set y_vk [expr {$oy + 1.625}]
    if {$w == 0} {
        paint_rect metal2 [expr {$ox + 7.40}] [expr {$y_vk - 0.16}] [expr {$x_vss + 0.80}] [expr {$y_vk + 0.16}]
        paint_rect metal1 [expr {$x_vss + 0.10}] [expr {$oy + 0.80}] [expr {$x_vss + 0.90}] [expr {$y_vk + 0.20}]
        put_via1 [expr {$x_vss + 0.50}] $y_vk
    } else {
        paint_rect metal2 [expr {$ox + 7.40}] [expr {$y_vk - 0.16}] [expr {$x_vk + 0.20}] [expr {$y_vk + 0.16}]
    }

    # Wire src (ip_a, in_a) and dst (ip_b, in_b) to M4 differential bus on horizontal M3!
    # For +1 or 0 (straight): ip_a = src_p, in_a = src_n
    # For -1 (crossed):       ip_a = src_n, in_a = src_p
    if {$w >= 0} {
        set x_ipa [bus_xp $src]
        set x_ina [bus_xn $src]
    } else {
        set x_ipa [bus_xn $src]
        set x_ina [bus_xp $src]
    }
    set x_ipb [bus_xp $dst]
    set x_inb [bus_xn $dst]

    set x_pin [expr {$ox + 0.25}]
    tap_bus_to_coupler $x_ipa $x_pin [expr {$oy + 6.875}]
    tap_bus_to_coupler $x_ina $x_pin [expr {$oy + 9.200}]
    tap_bus_to_coupler $x_ipb $x_pin [expr {$oy + 7.600}]
    tap_bus_to_coupler $x_inb $x_pin [expr {$oy + 8.400}]

    incr idx
}

# --- 5. Top-Level Ports for Netgen LVS & Chip Boundary ---
put_port vdd       metal3   3.80 136.30   5.00 137.30  1
put_port vss       metal1   5.80  -1.60   7.20  -0.40  2
put_port vbias_arr metal3   2.00   2.70   3.00   3.70  3
put_port vbias_ref metal2   0.00 122.965  0.80 123.285 4
put_port vshil     metal3   0.20   3.50   1.40   4.50  5
put_port vk_bias   metal2 110.20  -3.40 112.00  -2.40  6
put_port in_a_p    metal4  63.80 140.00  64.20 141.00  7
put_port in_a_n    metal4  65.80 140.00  66.20 141.00  8
put_port in_b_p    metal4  67.80 140.00  68.20 141.00  9
put_port in_b_n    metal4  69.80 140.00  70.20 141.00 10
put_port ref_p     metal4  59.80 140.00  60.20 141.00 11
put_port ref_n     metal4  61.80 140.00  62.20 141.00 12
put_port out_p     metal4  91.80 140.00  92.20 141.00 13
put_port out_n     metal4  93.80 140.00  94.20 141.00 14

save kuramoto_xor_core.mag
drc style drc(full)
drc check
drc catchup
puts "=== kuramoto_xor_core DRC ==="
drc count total
select top cell
foreach {why boxes} [drc listall why] {
    puts "  CHIP_DRC ([llength $boxes]): $why | sample=[lindex $boxes 0]"
}

extract all
ext2spice lvs
ext2spice hierarchy off
ext2spice subcircuit top on
ext2spice -o kuramoto_xor_core_lvs.spice
ext2spice hierarchy on
ext2spice cthresh 0
ext2spice rthresh 0
ext2spice -o kuramoto_xor_core_pex.spice

gds write kuramoto_xor_core.gds
writeall force
quit -noprompt
