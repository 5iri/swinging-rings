# ============================================================================
# mim_delay_cell (12.0 x 20.0 um) + mim_ring_osc4 (58.0 x 20.0 um) — AC-MIM SHIL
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
# CELL 1: mim_delay_cell (12.0 x 20.0 um)
# ============================================================================
cellname create mim_delay_cell
load mim_delay_cell
paint_rect nwell 0.00 10.20 12.00 20.00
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
foreach k {2 4} {
    set xk [lindex $txd $k]
    paint_rect metal1 [expr {$xk - 0.115}] 3.55 [expr {$xk + 0.115}] 5.25
}
foreach k {0 1 3 5 6} { put_via1 [lindex $txd $k] 3.55 }
paint_rect metal2 0.42 3.39 [expr {[lindex $txd 6] + 0.16}] 3.71
put_via1 0.58 3.55
set y_vb 1.625
paint_rect metal2 0.00 [expr {$y_vb - 0.16}] 12.00 [expr {$y_vb + 0.16}]
foreach g {1 2 3 4} {
    set gx [lindex $txg $g]
    paint_rect metal1 [expr {$gx - 0.14}] [expr {$y_vb - 0.14}] [expr {$gx + 0.14}] [expr {$tyg + 0.08}]
    put_via1 $gx $y_vb
}
foreach g {0 5} {
    set gx [lindex $txg $g]
    paint_rect metal1 [expr {$gx - 0.14}] 0.80 [expr {$gx + 0.14}] [expr {$tyg + 0.08}]
}
# --- REAL MIM CAP (w=2.0, l=6.0) at (3.92, 2.80) ---
box values 0um 0um 0um 0um
magic::gencell sky130::sky130_fd_pr__cap_mim_m3_1 Xshilcap w 2.0 l 6.0 nx 1 ny 1 doports 0
select cell Xshilcap
set _bb [box values]
set _x1 [magic::i2u [lindex $_bb 0]]
set _y1 [magic::i2u [lindex $_bb 1]]
move e [expr {3.92 - $_x1}]um
move n [expr {2.80 - $_y1}]um
identify Xshilcap
select clear
put_via1 7.00 5.10
paint_rect metal2 6.70 4.80 7.30 5.40
put_via2 7.00 5.10
paint_rect metal4 4.92 8.60 5.32 18.80
paint_rect metal4 0.00 18.60 12.00 19.00
put_port inp    metal2 0.20  [expr {$y_in - 0.16}]   0.80  [expr {$y_in + 0.16}]   1
put_port inn    metal2 11.20 [expr {$y_in - 0.16}]   11.80 [expr {$y_in + 0.16}]   2
put_port outp   metal2 9.40  [expr {$y_outp - 0.16}] 10.20 [expr {$y_outp + 0.16}] 3
put_port outn   metal2 1.80  [expr {$y_outn - 0.16}] 2.60  [expr {$y_outn + 0.16}] 4
put_port vbias  metal2 0.00  [expr {$y_vb - 0.16}]   0.80  [expr {$y_vb + 0.16}]   5
put_port shil_in metal4 0.00 18.60 0.80 19.00 6
put_port vdd    metal1 0.00  14.90  0.80  15.70  7
put_port vss    metal1 0.00  0.20   0.80  1.00   8
save mim_delay_cell.mag
drc style drc(full)
drc check
drc catchup
puts "=== mim_delay_cell DRC ==="
drc count total
select top cell
foreach {why boxes} [drc listall why] {
    puts "  MIM_DELAY_DRC ([llength $boxes]): $why | sample=[lindex $boxes 0]"
}
extract all
ext2spice lvs
ext2spice hierarchy off
ext2spice subcircuit top on
ext2spice -o mim_delay_cell_lvs.spice
ext2spice hierarchy on
ext2spice cthresh 0
ext2spice rthresh 0
ext2spice -o mim_delay_cell_pex.spice
gds write mim_delay_cell.gds

# ============================================================================
# CELL 2: rst_pi2_cell (10.0 x 10.0 um, verbatim proven version)
# ============================================================================
cellname create rst_pi2_cell
load rst_pi2_cell
paint_rect nwell 0.00 4.40 10.00 10.00
paint_rect metal1 0.00 9.30 10.00 9.95
paint_rect nsd    0.50 9.42 9.50 9.80
paint_rect li     0.60 9.46 9.40 9.79
for {set tx 1.0} {$tx <= 9.01} {set tx [expr {$tx + 1.0}]} {
    paint_rect nsc  [expr {$tx - 0.085}] 9.54 [expr {$tx + 0.085}] 9.71
    box values [expr {$tx - 0.085}]um 9.54um [expr {$tx + 0.085}]um 9.71um
    sky130::mcon_draw horz
}
paint_rect metal1 0.00 0.20 10.00 1.00
paint_rect psd    0.50 0.35 9.50 0.85
paint_rect li     0.60 0.40 9.40 0.80
for {set tx 1.0} {$tx <= 9.01} {set tx [expr {$tx + 1.0}]} {
    paint_rect psc  [expr {$tx - 0.085}] 0.515 [expr {$tx + 0.085}] 0.685
    box values [expr {$tx - 0.085}]um 0.515um [expr {$tx + 0.085}]um 0.685um
    sky130::mcon_draw horz
}
place_abutted_strip nfet_01v8 Xn1_strip 2.50 2.80 2.0 0.25 1 0 1
place_abutted_strip nfet_01v8 Xn2_strip 7.50 2.80 2.0 0.25 1 0 1
place_abutted_strip pfet_01v8 Xp1_strip 2.50 7.00 4.0 0.25 1 0 1
place_abutted_strip pfet_01v8 Xp2_strip 7.50 7.00 4.0 0.25 1 0 1
foreach x {2.50 7.50} { paint_rect metal1 [expr {$x - 0.18}] 1.35 [expr {$x + 0.18}] 1.63 }
foreach x {2.50 7.50} { paint_rect metal1 [expr {$x - 0.18}] 4.52 [expr {$x + 0.18}] 4.82 }
paint_rect metal1 1.84 2.14 2.42 2.71
paint_rect metal1 2.64 2.14 3.86 2.46
paint_rect metal1 6.74 2.14 7.36 2.46
paint_rect metal1 7.64 2.14 8.46 2.46
foreach x {2.23 2.77 7.23 7.77} {
    paint_rect metal1 [expr {$x - 0.15}] 5.90 [expr {$x + 0.15}] 6.50
}
paint_rect metal2 0.00 1.33 7.66 1.65
put_via1 2.50 1.49
put_via1 7.50 1.49
put_via1 2.00 2.55
paint_rect metal2 1.84 2.39 2.16 6.36
paint_rect metal2 0.00 6.04 2.42 6.36
put_via1 3.70 2.30
paint_rect metal2 3.54 1.84 3.86 6.36
paint_rect metal2 0.00 1.84 3.86 2.16
paint_rect metal2 3.11 5.44 4.43 5.76
put_via1 6.90 2.30
paint_rect metal2 6.74 2.30 7.12 9.95
paint_rect metal2 6.74 6.04 7.39 6.36
put_via1 8.30 2.30
paint_rect metal2 8.14 2.30 8.46 7.06
paint_rect metal2 7.99 6.74 10.00 7.06
paint_rect metal2 7.61 6.04 8.46 6.36
paint_rect metal2 2.58 6.04 3.86 6.36
put_via1 2.23 6.20
put_via1 2.77 6.20
put_via1 7.23 6.20
put_via1 7.77 6.20
paint_rect metal2 2.34 4.50 2.66 4.82
paint_rect metal2 7.34 4.50 7.66 4.82
put_via1 2.50 4.66
put_via1 7.50 4.66
paint_rect metal3 0.00 4.50 10.00 4.84
put_via2 2.50 4.66
put_via2 7.50 4.66
put_port ip     metal2 0.00 6.04 0.80 6.36 1
put_port in     metal2 6.60 9.10 7.20 9.70 2
put_port ref_qp metal2 0.00 1.84 0.80 2.16 3
put_port ref_qn metal2 9.20 6.74 10.00 7.06 4
put_port rst    metal2 0.00 1.33 0.80 1.65 5
put_port rstb   metal3 9.20 4.50 10.00 4.84 6
put_port vdd    metal1 0.00 9.45 0.80 9.95 7
put_port vss    metal1 0.00 0.20 0.80 1.00 8
save rst_pi2_cell.mag
drc style drc(full)
drc check
drc catchup
puts "=== rst_pi2_cell DRC ==="
drc count total
select top cell
foreach {why boxes} [drc listall why] {
    puts "  RST_DRC ([llength $boxes]): $why | sample=[lindex $boxes 0]"
}
extract all
ext2spice lvs
ext2spice hierarchy off
ext2spice subcircuit top on
ext2spice -o rst_pi2_cell_lvs.spice
ext2spice hierarchy on
ext2spice cthresh 0
ext2spice rthresh 0
ext2spice -o rst_pi2_cell_pex.spice
gds write rst_pi2_cell.gds

# ============================================================================
# CELL 3: mim_ring_osc4 (58.0 x 20.0 um) — 4x mim_delay_cell + rst_pi2_cell
# All signal routing on M3 TOP (y 15.5..19.5); shil_in stays M4.
# ============================================================================
cellname create mim_ring_osc4
load mim_ring_osc4
for {set k 0} {$k < 4} {incr k} {
    set ox [expr {$k * 12.0}]
    box values ${ox}um 0.2um ${ox}um 0.2um
    getcell mim_delay_cell
    identify Xst[expr {$k + 1}]
}
box values 48um 5.2um 48um 5.2um
getcell rst_pi2_cell
identify Xrst

proc route_sig_link {x_src y_src x_dst y_dst y_track} {
    # M2 source -> stacked via2+via3 to M4 vertical; M4 vertical to M3 horiz via via3
    put_via2 $x_src $y_src
    paint_rect metal3 [expr {$x_src - 0.27}] [expr {$y_src - 0.27}] [expr {$x_src + 0.27}] [expr {$y_src + 0.27}]
    put_via3 $x_src $y_src
    put_via2 $x_dst $y_dst
    paint_rect metal3 [expr {$x_dst - 0.27}] [expr {$y_dst - 0.27}] [expr {$x_dst + 0.27}] [expr {$y_dst + 0.27}]
    put_via3 $x_dst $y_dst
    paint_rect metal4 [expr {$x_src - 0.20}] $y_src [expr {$x_src + 0.20}] $y_track
    paint_rect metal4 [expr {$x_dst - 0.20}] $y_dst [expr {$x_dst + 0.20}] $y_track
    put_via3 $x_src $y_track
    paint_rect metal3 [expr {$x_src - 0.27}] [expr {$y_track - 0.27}] [expr {$x_src + 0.27}] [expr {$y_track + 0.27}]
    put_via3 $x_dst $y_track
    paint_rect metal3 [expr {$x_dst - 0.27}] [expr {$y_track - 0.27}] [expr {$x_dst + 0.27}] [expr {$y_track + 0.27}]
    paint_rect metal3 [expr {min($x_src, $x_dst) - 0.16}] [expr {$y_track - 0.16}] \
                      [expr {max($x_src, $x_dst) + 0.16}] [expr {$y_track + 0.16}]
}

# Stage 1 -> Stage 2 (s1p net y=15.00, s1n net y=15.75)
route_sig_link  9.80 9.00 12.50 8.075 15.00
route_sig_link  2.20 9.80 23.50 8.075 15.75
# Stage 2 -> Stage 3 (qp net y=15.00 reuse disjoint, qn net y=16.50)
route_sig_link 21.80 9.00 24.50 8.075 15.00
route_sig_link 14.20 9.80 35.50 8.075 16.50
# Stage 3 -> Stage 4 (s3p net y=15.00 reuse disjoint, s3n net y=15.75 reuse disjoint)
route_sig_link 33.80 9.00 36.50 8.075 15.00
route_sig_link 26.20 9.80 47.50 8.075 15.75
# Stage 4 -> Stage 1 crossover (ip net y=17.25, in net y=18.00)
route_sig_link 38.20 9.80  0.50 8.075 17.25
route_sig_link 45.80 9.00 11.50 8.075 18.00

# Top-level power/bias rail bridges (ensure continuity, same nets)
paint_rect metal1 0.00 14.90 58.00 15.70
paint_rect metal1 47.00 14.30 58.00 15.70
paint_rect metal1 47.50 0.20 48.50 6.00
paint_rect metal1 0.00  0.20 58.00  1.00
paint_rect metal2 0.00  1.465 48.00  1.785
# Top-level M4 shil_in rail 0..58 (overlaps subcell rails, same net)
paint_rect metal4 0.00 18.60 58.00 19.00

# Reset taps: ip (y=17.25) -> Xrst.ip (48..48.8, 11.04..11.36)
# ip horiz at y=17.25 x 0.34..38.36; extend to x=48.56 then drop
paint_rect metal3 38.04 17.09 48.56 17.41
paint_rect metal4 48.20 11.04 48.60 17.41
put_via3 48.40 17.25
paint_rect metal3 48.13 16.98 48.67 17.52
put_via2 48.40 11.20
paint_rect metal3 48.13 10.93 48.67 11.47
put_via3 48.40 11.20
paint_rect metal2 48.00 11.04 48.80 11.36
# Reset taps: in (y=18.00) -> Xrst.in (54.60..55.20, 14.10..14.70)
paint_rect metal3 45.64 17.84 55.06 18.16
paint_rect metal4 54.70 14.10 55.10 18.16
put_via3 54.90 18.00
paint_rect metal3 54.63 17.73 55.17 18.27
put_via2 54.90 14.40
paint_rect metal3 54.63 14.13 55.17 14.67
put_via3 54.90 14.40
paint_rect metal2 54.60 14.10 55.20 14.70

# Top-level port metal islands (ensure ports sit on top-level metal, same nets)
paint_rect metal2 48.00 6.84 48.80 7.16
paint_rect metal2 48.00 6.33 48.80 6.65
paint_rect metal2 57.20 11.74 58.00 12.06
paint_rect metal3 57.20 9.50 58.00 9.84

# Top-level Ports (12 pins)
put_port ip      metal3  0.34 17.09  1.20 17.41 1
put_port in      metal3 44.00 17.84 44.80 18.16 2
put_port qp      metal3 21.60 14.84 22.50 15.16 3
put_port qn      metal3 14.04 16.34 14.90 16.66 4
put_port vbias   metal2  0.00  1.465  0.80  1.785 5
put_port shil_in metal4  0.00 18.60  0.80 19.00 6
put_port ref_qp  metal2 48.00  6.84 48.80  7.16 7
put_port ref_qn  metal2 57.20 11.74 58.00 12.06 8
put_port rst     metal2 48.00  6.33 48.80  6.65 9
put_port rstb    metal3 57.20  9.50 58.00  9.84 10
put_port vdd     metal1  0.00 14.90  0.80 15.70 11
put_port vss     metal1  0.00  0.20  0.80  1.00 12

save mim_ring_osc4.mag
drc style drc(full)
drc check
drc catchup
puts "=== mim_ring_osc4 DRC ==="
drc count total
select top cell
foreach {why boxes} [drc listall why] {
    puts "  RING_DRC ([llength $boxes]): $why | sample=[lindex $boxes 0]"
}
extract all
ext2spice lvs
ext2spice hierarchy off
ext2spice subcircuit top on
ext2spice -o mim_ring_osc4_lvs.spice
ext2spice hierarchy on
ext2spice cthresh 0
ext2spice rthresh 0
ext2spice -o mim_ring_osc4_pex.spice
gds write mim_ring_osc4.gds
writeall force
quit -noprompt
