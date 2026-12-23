# ============================================================================
# W5: ps_quad_buf v3 — ALL nf=1 (dodges l=0.15 paired-gate-pad gencell quirk).
# 21 isolated fingers, 2.2 um pitch, bridge+drop routing. Calibrated geometry:
#   nf1: diffusions +-0.22 (0.23 wide), gate at 0; N gate pad above channel
#   (y_top+0.275 zone), P gate pad below (y_bot-0.32 zone); diffusion/gate
#   y-zones disjoint by ~0.16 um. Stubs never leave their own zone except
#   toward rails/buses (away from the other zone).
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

proc put_port {name layer x1 y1 x2 y2 port_idx} {
    box values ${x1}um ${y1}um ${x2}um ${y2}um
    label $name c $layer
    port make $port_idx
}

# Place ONE nf=1 finger. Returns dict(xd0 xd1 xg yg yb yt).
proc place_nf1 {devtype instname cx cy w l topc botc} {
    box values 0um 0um 0um 0um
    magic::gencell sky130::sky130_fd_pr__${devtype} $instname \
        w $w l $l nf 1 m 1 guard 0 topc $topc botc $botc conn_gates 0 \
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
    # calibrated nf1 offsets (l=0.15..0.5 all similar; diffusion +-0.22 typ,
    # use +-0.24 window with 0.20-wide stubs for margin)
    set xd0 [expr {$cx - 0.22}]
    set xd1 [expr {$cx + 0.22}]
    set xg $cx
    set yb [expr {$cy - $w / 2.0}]
    set yt [expr {$cy + $w / 2.0}]
    set gate_off [expr {$is_pfet ? 0.32 : 0.275}]
    set yg [expr {$botc ? ($yb - $gate_off) : ($yt + $gate_off)}]
    return [dict create xd0 $xd0 xd1 $xd1 xg $xg yg $yg yb $yb yt $yt]
}

# ============================================================================
# CELL: ps_quad_buf (34.0 x 14.0 um, 21x nf=1)
#   P row cy=9.5: Xp1a Xp1b (w3, in->mid) + Xp2 x12 (w4, mid->out)
#   N row cy=3.5: Xn1 (w3) + Xn2 x6 (w4)
# ============================================================================
cellname create ps_quad_buf
load ps_quad_buf

paint_rect nwell 0.00 6.00 34.00 14.00

paint_rect metal1 0.00 12.90 34.00 13.70
paint_rect nsd    0.50 13.05 33.50 13.55
paint_rect li     0.60 13.10 33.40 13.50
for {set tx 1.0} {$tx <= 33.01} {set tx [expr {$tx + 1.0}]} {
    paint_rect nsc  [expr {$tx - 0.085}] 13.215 [expr {$tx + 0.085}] 13.385
    box values [expr {$tx - 0.085}]um 13.215um [expr {$tx + 0.085}]um 13.385um
    sky130::mcon_draw horz
}

paint_rect metal1 0.00 0.20 34.00 1.00
paint_rect psd    0.50 0.35 33.50 0.85
paint_rect li     0.60 0.40 33.40 0.80
for {set tx 1.0} {$tx <= 33.01} {set tx [expr {$tx + 1.0}]} {
    paint_rect psc  [expr {$tx - 0.085}] 0.515 [expr {$tx + 0.085}] 0.685
    box values [expr {$tx - 0.085}]um 0.515um [expr {$tx + 0.085}]um 0.685um
    sky130::mcon_draw horz
}

set p_cy 9.50
set n_cy 3.50
# P fingers: 2x w3 (inv1) at x=4,6.2 ; 12x w4 (inv2) at x=10..32.2 step 2.0
set p1x {4.00 6.20}
set p2x {}
for {set i 0} {$i < 12} {incr i} { lappend p2x [expr {10.00 + $i * 2.0}] }
# N fingers: 1x w3 at x=5.1 ; 6x w4 COINCIDENT with p2 x (gate vias merge, same net).
set n1x 5.10
set n2x {10.00 14.00 18.00 22.00 26.00 30.00}

set idx 0
set p1d {}
foreach px $p1x {
    set d [place_nf1 pfet_01v8 Xp1_$idx $px $p_cy 3 0.15 0 1]
    lappend p1d $d
    incr idx
}
set idx 0
set p2d {}
foreach px $p2x {
    set d [place_nf1 pfet_01v8 Xp2_$idx $px $p_cy 4 0.15 0 1]
    lappend p2d $d
    incr idx
}
set n1 [place_nf1 nfet_01v8 Xn1 $n1x $n_cy 3 0.15 1 0]
set idx 0
set n2d {}
foreach nx $n2x {
    set d [place_nf1 nfet_01v8 Xn2_$idx $nx $n_cy 4 0.15 1 0]
    lappend n2d $d
    incr idx
}

# Bus tracks
set y_out 4.90
set y_in  6.10
set y_mid 7.20
paint_rect metal2 2.00 [expr {$y_in - 0.16}] 8.00 [expr {$y_in + 0.16}]
paint_rect metal2 2.00 [expr {$y_mid - 0.16}] 33.00 [expr {$y_mid + 0.16}]
paint_rect metal2 8.00 [expr {$y_out - 0.16}] 33.00 [expr {$y_out + 0.16}]

# VDD: every P finger has one VDD diff. Convention: xd0=VDD for inv (drain out on xd1).
# Inv1 P: xd0=VDD (up), xd1=mid. Inv2 P: xd0=VDD, xd1=out — but adjacent fingers
# share nothing (isolated), so per-finger choice is free. Use xd0=VDD always.
foreach d [concat $p1d $p2d] {
    set xd0 [dict get $d xd0]
    paint_rect metal1 [expr {$xd0 - 0.10}] $p_cy [expr {$xd0 + 0.10}] 13.10
}
# VSS: xd1=VSS (down), xd0=signal.
paint_rect metal1 [expr {[dict get $n1 xd1] - 0.10}] 0.80 [expr {[dict get $n1 xd1] + 0.10}] $n_cy
foreach d $n2d {
    set xd1 [dict get $d xd1]
    paint_rect metal1 [expr {$xd1 - 0.10}] 0.80 [expr {$xd1 + 0.10}] $n_cy
}

# Gates to buses (short stubs, stay in gate zone + to bus; 0.20 wide)
foreach d $p1d {
    set xg [dict get $d xg]; set yg [dict get $d yg]
    paint_rect metal1 [expr {$xg - 0.10}] $y_in [expr {$xg + 0.10}] [expr {$yg + 0.05}]
    put_via1 $xg $y_in
}
set xg [dict get $n1 xg]; set yg [dict get $n1 yg]
paint_rect metal1 [expr {$xg - 0.10}] [expr {$yg - 0.05}] [expr {$xg + 0.10}] [expr {$y_in + 0.14}]
put_via1 $xg $y_in
foreach d $p2d {
    set xg [dict get $d xg]; set yg [dict get $d yg]
    paint_rect metal1 [expr {$xg - 0.10}] $y_mid [expr {$xg + 0.10}] [expr {$yg + 0.05}]
    put_via1 $xg $y_mid
}
foreach d $n2d {
    set xg [dict get $d xg]; set yg [dict get $d yg]
    paint_rect metal1 [expr {$xg - 0.10}] [expr {$yg - 0.05}] [expr {$xg + 0.10}] [expr {$y_mid + 0.14}]
    put_via1 $xg $y_mid
}

# mid: P1 xd1 (right side) jog RIGHT 0.55 to clear via (dodges 0.44-pitch via clash).
foreach d $p1d {
    set xm [dict get $d xd1]
    paint_rect metal1 [expr {$xm - 0.10}] [expr {$p_cy - 0.10}] [expr {$xm + 0.55}] [expr {$p_cy + 0.10}]
    put_via1 [expr {$xm + 0.45}] $p_cy
}
set p1v1 [expr {[dict get [lindex $p1d 1] xd1] + 0.45}]
paint_rect metal2 2.84 [expr {$p_cy - 0.16}] [expr {$p1v1 + 0.16}] [expr {$p_cy + 0.16}]
paint_rect metal1 2.84 $y_mid 3.16 $p_cy
put_via1 3.00 $y_mid
put_via1 3.00 $p_cy
# N1 xd0 (left side) jog LEFT 0.55.
set n1m [dict get $n1 xd0]
paint_rect metal1 [expr {$n1m - 0.55}] [expr {$n_cy - 0.10}] [expr {$n1m + 0.10}] [expr {$n_cy + 0.10}]
put_via1 [expr {$n1m - 0.45}] $n_cy
paint_rect metal2 2.84 [expr {$n_cy - 0.16}] [expr {$n1m + 0.16}] [expr {$n_cy + 0.16}]
paint_rect metal1 2.84 $n_cy 3.16 [expr {$y_mid + 0.14}]
put_via1 3.00 $n_cy

# out: P2 xd1 jog RIGHT 0.55; LAST finger jog extends to drop x (shared via).
set pi 0
set pn [llength $p2d]
foreach d $p2d {
    set xo [dict get $d xd1]
    if {$pi == $pn - 1} {
        paint_rect metal1 [expr {$xo - 0.10}] [expr {$p_cy - 0.10}] 33.10 [expr {$p_cy + 0.10}]
    } else {
        paint_rect metal1 [expr {$xo - 0.10}] [expr {$p_cy - 0.10}] [expr {$xo + 0.55}] [expr {$p_cy + 0.10}]
        put_via1 [expr {$xo + 0.45}] $p_cy
    }
    incr pi
}
set p2first [dict get [lindex $p2d 0] xd1]
paint_rect metal2 [expr {$p2first - 0.16}] [expr {$p_cy - 0.16}] 33.16 [expr {$p_cy + 0.16}]
paint_rect metal1 32.84 $y_out 33.16 $p_cy
put_via1 33.00 $y_out
put_via1 33.00 $p_cy
# N2 xd0 jog LEFT 0.55.
foreach d $n2d {
    set xo [dict get $d xd0]
    paint_rect metal1 [expr {$xo - 0.55}] [expr {$n_cy - 0.10}] [expr {$xo + 0.10}] [expr {$n_cy + 0.10}]
    put_via1 [expr {$xo - 0.45}] $n_cy
}
set n2v0 [expr {[dict get [lindex $n2d 0] xd0] - 0.45}]
paint_rect metal2 [expr {$n2v0 - 0.16}] [expr {$n_cy - 0.16}] 33.16 [expr {$n_cy + 0.16}]
paint_rect metal1 32.84 $n_cy 33.16 [expr {$y_out + 0.14}]
put_via1 33.00 $n_cy

put_port in   metal2 2.00 [expr {$y_in - 0.16}] 2.80 [expr {$y_in + 0.16}] 1
put_port out  metal2 32.84 [expr {$y_out - 0.16}] 33.60 [expr {$y_out + 0.16}] 2
put_port vdd  metal1 0.00 12.90 0.80 13.70 3
put_port vss  metal1 0.00 0.20 0.80 1.00 4

save ps_quad_buf.mag
drc style drc(full)
drc check
drc catchup
puts "=== ps_quad_buf DRC ==="
drc count total
select top cell
foreach {why boxes} [drc listall why] {
    puts "  QBUF_DRC ([llength $boxes]): $why | sample=[lindex $boxes 0]"
}

extract all
ext2spice lvs
ext2spice hierarchy off
ext2spice subcircuit top on
ext2spice -o ps_quad_buf_lvs.spice
ext2spice hierarchy on
ext2spice cthresh 0
ext2spice rthresh 0
ext2spice -o ps_quad_buf_pex.spice

gds write ps_quad_buf.gds
