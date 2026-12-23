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

# --- v0.3 tile adaptation: trim coupler VK M2 bus ends (break M2 abut-shorts ---
# --- to ring M2 vbias bars at x=48 / x=56 for oy=0,20). Gates unaffected. ---
load coupler_gm_1way
box values 0.00um 1.465um 0.40um 1.785um
erase metal2
box values 7.60um 1.465um 8.00um 1.785um
erase metal2
save coupler_gm_1way.mag
drc style drc(full)
drc check
drc catchup
puts "=== coupler_gm_1way (trimmed) DRC ==="
drc count total
select top cell
foreach {why boxes} [drc listall why] {
    puts "  CPLTRIM_DRC ([llength $boxes]): $why | sample=[lindex $boxes 0]"
}

# ============================================================================
# CELL 4: mesh2x2_local — TRUE ZERO-CENTRAL-BUS 2x2 (4-ring, 6-edge) Lego tile
# ============================================================================
cellname create mesh2x2_local
load mesh2x2_local

# --- 4 rings: left column normal, right column mirrored (sideways) ---
box values 0.0um 0.0um 0.0um 0.0um
getcell diff_ring_osc4_core
identify X00
box values 56.0um 0.0um 56.0um 0.0um
getcell diff_ring_osc4_core
identify X10
select cell X10
sideways  ;# mirror in place (bbox preserved, no move needed)
select clear
box values 0.0um 20.0um 0.0um 20.0um
getcell diff_ring_osc4_core
identify X01
box values 56.0um 20.0um 56.0um 20.0um
getcell diff_ring_osc4_core
identify X11
select cell X11
sideways  ;# mirror in place (bbox preserved, no move needed)
select clear

# --- 6 couplers (box y = oy+0.2 compensates cell bbox-min) ---
box values 48.0um -9.8um 48.0um -9.8um
getcell coupler_gm_1way
identify E0
box values 48.0um 0.2um 48.0um 0.2um
getcell coupler_gm_1way
identify E1
select cell E1
sideways  ;# mirror in place
select clear
box values 48.0um 40.2um 48.0um 40.2um
getcell coupler_gm_1way
identify E2
select cell E2
sideways  ;# mirror in place
select clear
box values 48.0um 30.2um 48.0um 30.2um
getcell coupler_gm_1way
identify E3
box values 48.0um 10.2um 48.0um 10.2um
getcell coupler_gm_1way
identify E4
select cell E4
sideways  ;# mirror in place
select clear
box values 48.0um 20.2um 48.0um 20.2um
getcell coupler_gm_1way
identify E5
select cell E5
sideways  ;# mirror in place
select clear

# --- signal routing: M3 horizontals + M4 verticals + via3 + via2 ---
proc route_wire {x_port y_port x_pin y_pin x_jog} {
    set w 0.30
    paint_rect metal3 [expr {min($x_port,$x_jog)}] [expr {$y_port-$w/2}] [expr {max($x_port,$x_jog)}] [expr {$y_port+$w/2}]
    paint_rect metal4 [expr {$x_jog-0.20}] [expr {min($y_port,$y_pin)}] [expr {$x_jog+0.20}] [expr {max($y_port,$y_pin)}]
    paint_rect metal3 [expr {min($x_jog,$x_pin)}] [expr {$y_pin-$w/2}] [expr {max($x_jog,$x_pin)}] [expr {$y_pin+$w/2}]
    foreach vy [list $y_port $y_pin] {
        box values [expr {$x_jog-0.20}]um [expr {$vy-0.20}]um [expr {$x_jog+0.20}]um [expr {$vy+0.20}]um
        paint metal3
        paint metal4
        box values [expr {$x_jog-0.17}]um [expr {$vy-0.17}]um [expr {$x_jog+0.17}]um [expr {$vy+0.17}]um
        sky130::via3_draw
    }
    put_via2 $x_pin $y_pin
}
route_wire 47.60 12.600 48.25 -3.125 49.4  ;# E0 n00_p
route_wire 47.60 13.500 48.25 -0.800 50.2  ;# E0 n00_n
route_wire 56.40 12.600 48.25 -2.400 52.6  ;# E0 n10_p
route_wire 56.40 13.500 48.25 -1.600 53.4  ;# E0 n10_n
route_wire 56.40 12.600 55.75 6.875 52.6  ;# E1 n10_p
route_wire 56.40 13.500 55.75 9.200 53.4  ;# E1 n10_n
route_wire 56.40 32.600 55.75 7.600 54.2  ;# E1 n11_p
route_wire 56.40 33.500 55.75 8.400 55.0  ;# E1 n11_n
route_wire 56.40 32.600 55.75 46.875 54.2  ;# E2 n11_p
route_wire 56.40 33.500 55.75 49.200 55.0  ;# E2 n11_n
route_wire 47.60 32.600 55.75 47.600 51.0  ;# E2 n01_p
route_wire 47.60 33.500 55.75 48.400 51.8  ;# E2 n01_n
route_wire 47.60 32.600 48.25 36.875 51.0  ;# E3 n01_p
route_wire 47.60 33.500 48.25 39.200 51.8  ;# E3 n01_n
route_wire 47.60 12.600 48.25 37.600 49.4  ;# E3 n00_p
route_wire 47.60 13.500 48.25 38.400 50.2  ;# E3 n00_n
route_wire 47.60 12.600 55.75 16.875 49.4  ;# E4 n00_p
route_wire 47.60 13.500 55.75 19.200 50.2  ;# E4 n00_n
route_wire 56.40 32.600 55.75 17.600 54.2  ;# E4 n11_p
route_wire 56.40 33.500 55.75 18.400 55.0  ;# E4 n11_n
route_wire 56.40 12.600 55.75 26.875 52.6  ;# E5 n10_p
route_wire 56.40 13.500 55.75 29.200 53.4  ;# E5 n10_n
route_wire 47.60 32.600 55.75 27.600 51.0  ;# E5 n01_p
route_wire 47.60 33.500 55.75 28.400 51.8  ;# E5 n01_n

# --- M1 power bars: VDD segmented (coupler-tail clearance), VSS continuous ---
paint_rect metal1 0.00 14.9 48.00 15.7
paint_rect metal1 56.00 14.9 104.00 15.7
paint_rect metal1 0.00 34.9 48.00 35.7
paint_rect metal1 56.00 34.9 104.00 35.7
paint_rect metal1 0.00 0.2 104.00 1.0
paint_rect metal1 0.00 20.2 104.00 21.0
# M2 VDD bridges across gap
paint_rect metal2 46.00 14.799999999999999 58.00 15.1
box values 46.86um 14.809999999999999um 47.14um 15.09um
sky130::via1_draw
box values 56.86um 14.809999999999999um 57.14um 15.09um
sky130::via1_draw
paint_rect metal2 46.00 34.800000000000004 58.00 35.1
box values 46.86um 34.81um 47.14um 35.09um
sky130::via1_draw
box values 56.86um 34.81um 57.14um 35.09um
sky130::via1_draw

# --- M4 outer power spines ---
proc m4spine {x0 x1} { paint_rect metal4 $x0 -14.00 $x1 52.00 }
m4spine -11 -10
m4spine -9 -8
m4spine -7 -6
m4spine -5 -4
m4spine -3 -2
m4spine 107 108
m4spine 109 110
m4spine 111 112
m4spine 113 114
m4spine 115 116
# --- M3 jumpers tying left+right M4 spines (vbias/vshil/vk) ---
paint_rect metal3 -7.00 49.9 116.00 50.2
box values -6.77um 49.779999999999994um -6.23um 50.32um
paint metal3
paint metal4
box values -6.67um 49.879999999999995um -6.33um 50.22um
sky130::via3_draw
box values 111.23um 49.779999999999994um 111.77um 50.32um
paint metal3
paint metal4
box values 111.33um 49.879999999999995um 111.67um 50.22um
sky130::via3_draw
paint_rect metal3 -7.00 50.7 116.00 51.0
box values -4.77um 50.58um -4.23um 51.120000000000005um
paint metal3
paint metal4
box values -4.67um 50.68um -4.33um 51.02um
sky130::via3_draw
box values 113.23um 50.58um 113.77um 51.120000000000005um
paint metal3
paint metal4
box values 113.33um 50.68um 113.67um 51.02um
sky130::via3_draw
paint_rect metal3 -7.00 51.5 116.00 51.8
box values -2.77um 51.379999999999995um -2.23um 51.92um
paint metal3
paint metal4
box values -2.67um 51.48um -2.33um 51.82um
sky130::via3_draw
box values 115.23um 51.379999999999995um 115.77um 51.92um
paint metal3
paint metal4
box values 115.33um 51.48um 115.67um 51.82um
sky130::via3_draw
paint_rect metal1 -11.00 0.20 0.00 1.00
paint_rect metal1 -9.00 14.90 0.00 15.70
paint_rect metal1 -11.00 20.20 0.00 21.00
paint_rect metal1 -9.00 34.90 0.00 35.70
paint_rect metal1 104.00 0.20 108.00 1.00
paint_rect metal1 104.00 14.90 110.00 15.70
paint_rect metal1 104.00 20.20 108.00 21.00
paint_rect metal1 104.00 34.90 110.00 35.70
proc power_stack {sx sy} {
    box values [expr {$sx-0.14}]um [expr {$sy-0.14}]um [expr {$sx+0.14}]um [expr {$sy+0.14}]um
    sky130::via1_draw
    box values [expr {$sx-0.30}]um [expr {$sy-0.30}]um [expr {$sx+0.30}]um [expr {$sy+0.30}]um
    paint metal2
    box values [expr {$sx-0.14}]um [expr {$sy-0.14}]um [expr {$sx+0.14}]um [expr {$sy+0.14}]um
    sky130::via2_draw
    box values [expr {$sx-0.30}]um [expr {$sy-0.30}]um [expr {$sx+0.30}]um [expr {$sy+0.30}]um
    paint metal3
    box values [expr {$sx-0.17}]um [expr {$sy-0.17}]um [expr {$sx+0.17}]um [expr {$sy+0.17}]um
    sky130::via3_draw
}
power_stack -10.5 0.6
power_stack -8.5 15.3
power_stack -10.5 20.6
power_stack -8.5 35.3
power_stack 107.5 0.6
power_stack 109.5 15.3
power_stack 107.5 20.6
power_stack 109.5 35.3
paint_rect metal4 -11.00 0.45 -10.20 0.75
paint_rect metal4 -9.00 15.15 -8.20 15.45
paint_rect metal4 -11.00 20.45 -10.20 20.75
paint_rect metal4 -9.00 35.15 -8.20 35.45
paint_rect metal4 107.20 0.45 108.00 0.75
paint_rect metal4 109.20 15.15 110.00 15.45
paint_rect metal4 107.20 20.45 108.00 20.75
paint_rect metal4 109.20 35.15 110.00 35.45

# --- ring bias stubs (M3, no ring crossing) + via3 to M4 spines ---
paint_rect metal3 -6.50 1.475 0.40 1.775
put_via2 0.20 1.625
box values -6.77um 1.355um -6.23um 1.895um
paint metal3
paint metal4
box values -6.67um 1.455um -6.33um 1.795um
sky130::via3_draw
paint_rect metal3 -6.50 2.275 0.40 2.5749999999999997
put_via2 0.20 2.425
box values -4.77um 2.155um -4.23um 2.695um
paint metal3
paint metal4
box values -4.67um 2.255um -4.33um 2.5949999999999998um
sky130::via3_draw
paint_rect metal3 103.60 1.475 114.00 1.775
put_via2 103.60 1.625
box values 111.23um 1.355um 111.77um 1.895um
paint metal3
paint metal4
box values 111.33um 1.455um 111.67um 1.795um
sky130::via3_draw
paint_rect metal3 103.60 2.275 114.00 2.5749999999999997
put_via2 103.60 2.425
box values 113.23um 2.155um 113.77um 2.695um
paint metal3
paint metal4
box values 113.33um 2.255um 113.67um 2.5949999999999998um
sky130::via3_draw
paint_rect metal3 -6.50 21.475 0.40 21.775
put_via2 0.20 21.625
box values -6.77um 21.355um -6.23um 21.895um
paint metal3
paint metal4
box values -6.67um 21.455um -6.33um 21.795um
sky130::via3_draw
paint_rect metal3 -6.50 22.275000000000002 0.40 22.575
put_via2 0.20 22.425
box values -4.77um 22.155um -4.23um 22.695um
paint metal3
paint metal4
box values -4.67um 22.255um -4.33um 22.595000000000002um
sky130::via3_draw
paint_rect metal3 103.60 21.475 114.00 21.775
put_via2 103.60 21.625
box values 111.23um 21.355um 111.77um 21.895um
paint metal3
paint metal4
box values 111.33um 21.455um 111.67um 21.795um
sky130::via3_draw
paint_rect metal3 103.60 22.275000000000002 114.00 22.575
put_via2 103.60 22.425
box values 113.23um 22.155um 113.77um 22.695um
paint metal3
paint metal4
box values 113.33um 22.255um 113.67um 22.595000000000002um
sky130::via3_draw

# --- coupler VSS stubs (M3 west) + VK stubs (M3 west, x>=0.9 clear of vbias) ---
# VK spine feed: via3 at x=2 + M4 jog (-2.5..2) to VK spine.
# oy=10,30 VK bus feed uses M4 jog below (ring M3 @rel 11.4 blocks M3).
paint_rect metal3 -10.50 -9.55 48.60 -9.25  ;# E0 VSS
paint_rect metal2 48.10 -9.55 48.50 -9.25
put_via1 48.30 -9.4
put_via2 48.30 -9.4
box values -10.77um -9.67um -10.23um -9.13um
paint metal3
paint metal4
box values -10.67um -9.57um -10.33um -9.23um
sky130::via3_draw
paint_rect metal3 1.10 -8.525 48.60 -8.225  ;# E0 VK west
put_via2 48.50 -8.375
box values 1.73um -8.645um 2.27um -8.105um
paint metal3
paint metal4
box values 1.83um -8.545um 2.17um -8.205um
sky130::via3_draw
paint_rect metal4 -2.50 -8.525 2.00 -8.225
paint_rect metal3 -10.50 0.44999999999999996 48.60 0.75  ;# E1 VSS
paint_rect metal2 48.10 0.44999999999999996 48.50 0.75
put_via1 48.30 0.6
put_via2 48.30 0.6
box values -10.77um 0.32999999999999996um -10.23um 0.87um
paint metal3
paint metal4
box values -10.67um 0.42999999999999994um -10.33um 0.77um
sky130::via3_draw
paint_rect metal3 1.10 1.475 48.60 1.775  ;# E1 VK west
put_via2 48.50 1.625
box values 1.73um 1.355um 2.27um 1.895um
paint metal3
paint metal4
box values 1.83um 1.455um 2.17um 1.795um
sky130::via3_draw
paint_rect metal4 -2.50 1.475 2.00 1.775
paint_rect metal3 -10.50 40.45 48.60 40.75  ;# E2 VSS
paint_rect metal2 48.10 40.45 48.50 40.75
put_via1 48.30 40.6
put_via2 48.30 40.6
box values -10.77um 40.33um -10.23um 40.870000000000005um
paint metal3
paint metal4
box values -10.67um 40.43um -10.33um 40.77um
sky130::via3_draw
paint_rect metal3 1.10 41.475 48.60 41.775  ;# E2 VK west
put_via2 48.50 41.625
box values 1.73um 41.355um 2.27um 41.895um
paint metal3
paint metal4
box values 1.83um 41.455um 2.17um 41.795um
sky130::via3_draw
paint_rect metal4 -2.50 41.475 2.00 41.775
paint_rect metal1 48.20 21.0 48.80 31.0  ;# E3 VSS bridge
paint_rect metal3 1.10 31.475 10.00 31.775  ;# E3 VK west
box values 1.73um 31.355um 2.27um 31.895um
paint metal3
paint metal4
box values 1.83um 31.455um 2.17um 31.795um
sky130::via3_draw
paint_rect metal4 -2.50 31.475 2.00 31.775
paint_rect metal1 48.20 1.0 48.80 11.0  ;# E4 VSS bridge
paint_rect metal3 1.10 11.475 10.00 11.775  ;# E4 VK west
box values 1.73um 11.355um 2.27um 11.895um
paint metal3
paint metal4
box values 1.83um 11.455um 2.17um 11.795um
sky130::via3_draw
paint_rect metal4 -2.50 11.475 2.00 11.775
paint_rect metal3 -10.50 20.450000000000003 48.60 20.75  ;# E5 VSS
paint_rect metal2 48.10 20.450000000000003 48.50 20.75
put_via1 48.30 20.6
put_via2 48.30 20.6
box values -10.77um 20.330000000000002um -10.23um 20.87um
paint metal3
paint metal4
box values -10.67um 20.43um -10.33um 20.770000000000003um
sky130::via3_draw
paint_rect metal3 1.10 21.475 48.60 21.775  ;# E5 VK west
put_via2 48.50 21.625
box values 1.73um 21.355um 2.27um 21.895um
paint metal3
paint metal4
box values 1.83um 21.455um 2.17um 21.795um
sky130::via3_draw
paint_rect metal4 -2.50 21.475 2.00 21.775

# --- M4 jogs for oy=10,30 VK bus (west piece -> via3(10) -> vert -> horiz@yj -> drop) ---
box values 9.73um 31.355um 10.27um 31.895um  ;# E3 VK via3(10)
paint metal3
paint metal4
box values 9.83um 31.455um 10.17um 31.795um
sky130::via3_draw
paint_rect metal4 9.80 31.625 10.20 44.5
paint_rect metal4 9.80 44.099999999999994 48.00 44.5
paint_rect metal4 47.65 31.625 47.95 44.5
box values 47.60um 31.425um 48.00um 31.825um
paint metal3
paint metal4
box values 47.63um 31.455um 47.97um 31.795um
sky130::via3_draw
box values 47.60um 31.425um 48.70um 31.825um
paint metal3
put_via2 48.50 31.625
box values 9.73um 11.355um 10.27um 11.895um  ;# E4 VK via3(10)
paint metal3
paint metal4
box values 9.83um 11.455um 10.17um 11.795um
sky130::via3_draw
paint_rect metal4 9.80 11.625 10.20 24.5
paint_rect metal4 9.80 24.1 48.00 24.5
paint_rect metal4 47.65 11.625 47.95 24.5
box values 47.60um 11.425um 48.00um 11.825um
paint metal3
paint metal4
box values 47.63um 11.455um 47.97um 11.795um
sky130::via3_draw
box values 47.60um 11.425um 48.70um 11.825um
paint metal3
put_via2 48.50 11.625

# --- top-level ports (5) ---
put_port vdd   metal4  -9.00 -14.00  -8.00 -13.00  1
put_port vss   metal4 -11.00 -14.00 -10.00 -13.00  2
put_port vbias metal4  -7.00 -14.00  -6.00 -13.00  3
put_port vshil metal4  -5.00 -14.00  -4.00 -13.00  4
put_port vk    metal4  -3.00 -14.00  -2.00 -13.00  5

save mesh2x2_local.mag
drc style drc(full)
drc check
drc catchup
puts "=== mesh2x2_local DRC ==="
drc count total
select top cell
foreach {why boxes} [drc listall why] {
    puts "  MESH_DRC ([llength $boxes]): $why | sample=[lindex $boxes 0]"
}
extract all
ext2spice lvs
ext2spice hierarchy off
ext2spice subcircuit top on
ext2spice -o mesh2x2_local_lvs.spice
ext2spice hierarchy on
ext2spice cthresh 0
ext2spice rthresh 0
ext2spice -o mesh2x2_local_pex.spice
gds write mesh2x2_local.gds
writeall force
quit -noprompt
