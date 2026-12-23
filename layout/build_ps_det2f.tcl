# ============================================================================
# W3 A1: ps_det2f v3 — FIXED di/dq gate-via short + DRC (from W5 proto_det.tcl).
# W5 bug: ci gate vias at (43.17,8.25)/(43.99,7.75) sat in the 0.56 um
# inter-diffusion-pad window where the 0.38 um via1 M1 enclosure touched /
# violated vs the neighbor diffusion pad (dq: 5 nm touch onto Xcq drain =
# out/dq LVS short; di: 0.025 um gap = metal1 spacing DRC error).
# Fix: M1 stubs run from diffusion/gate pads down to clear-zone tracks
# (diffusion pads end at y=6.50, gate pads live at y>=9.66); vias land at
# y_di=5.00 / y_dq=6.00 with >=0.18 um clearance to every foreign M1 polygon.
# st drop narrowed to [43.42-43.60] (>=0.19 um to dq gate via enclosure).
# Placement (x): P row 20.5..43 / N row 20.5..47. Aligned en/out/mid vias.
# Routing idioms from qbuf v3 (bridge+drop, centered vias, no jog offsets).
# ============================================================================

set ::netlog [open "netlog.txt" w]
set ::cur_net "none"
proc paint_rect {layer x1 y1 x2 y2} {
    set lx [expr {min($x1, $x2)}]
    set rx [expr {max($x1, $x2)}]
    set by [expr {min($y1, $y2)}]
    set ty [expr {max($y1, $y2)}]
    box values ${lx}um ${by}um ${rx}um ${ty}um
    paint $layer
    if {$layer eq "metal2"} {
        puts $::netlog "M2 $::cur_net $lx $by $rx $ty"
    }
    if {$layer eq "metal1"} {
        puts $::netlog "M1 $::cur_net $lx $by $rx $ty"
    }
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
    set off [expr {$l / 2.0 + 0.145}]
    return [dict create xd0 [expr {$cx - $off}] xd1 [expr {$cx + $off}] xg $cx \
        yb [expr {$cy - $w / 2.0}] yt [expr {$cy + $w / 2.0}] \
        yg [expr {$botc ? ($cy - $w / 2.0 - 0.32) : ($cy + $w / 2.0 + 0.275)}]]
}

proc place_strip {devtype instname cx cy w l nf topc botc} {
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
    set x_left [expr {$cx - ($nf * $pitch + 0.29) / 2.0}]
    set xd {}
    for {set k 0} {$k <= $nf} {incr k} {
        lappend xd [expr {$x_left + 0.145 + $k * $pitch}]
    }
    set xg {}
    for {set g 0} {$g < $nf} {incr g} {
        lappend xg [expr {$x_left + 0.145 + $pitch / 2.0 + $g * $pitch}]
    }
    return [dict create xd $xd xg $xg \
        yb [expr {$cy - $w / 2.0}] yt [expr {$cy + $w / 2.0}] \
        yg [expr {$botc ? ($cy - $w / 2.0 - 0.32) : ($cy + $w / 2.0 + 0.275)}]]
}

# ============================================================================
cellname create ps_det2f
load ps_det2f

paint_rect nwell 0.00 16.00 50.00 30.00

paint_rect metal1 0.00 28.00 50.00 28.80
paint_rect nsd    0.50 28.15 49.50 28.65
paint_rect li     0.60 28.20 49.40 28.60
for {set tx 1.0} {$tx <= 49.01} {set tx [expr {$tx + 1.0}]} {
    paint_rect nsc  [expr {$tx - 0.085}] 28.315 [expr {$tx + 0.085}] 28.485
    box values [expr {$tx - 0.085}]um 28.315um [expr {$tx + 0.085}]um 28.485um
    sky130::mcon_draw horz
}
paint_rect metal1 0.00 0.20 50.00 1.00
paint_rect psd    0.50 0.35 49.50 0.85
paint_rect li     0.60 0.40 49.40 0.80
for {set tx 1.0} {$tx <= 49.01} {set tx [expr {$tx + 1.0}]} {
    paint_rect psc  [expr {$tx - 0.085}] 0.515 [expr {$tx + 0.085}] 0.685
    box values [expr {$tx - 0.085}]um 0.515um [expr {$tx + 0.085}]um 0.685um
    sky130::mcon_draw horz
}

set p_cy 22.50
set n_cy 8.00

# --- Triode NFET pull-down (DRC-driven 82k replacement) at left, N row ---
set m_resn [place_nf1 nfet_01v8 Xresn 8.0 $n_cy 0.42 13 1 0]

# --- P row ---
set m_master [place_nf1 pfet_01v8 Xmaster 20.5 $p_cy 2 1 0 1]
set m_mirror [place_nf1 pfet_01v8 Xmirror 23.5 $p_cy 3 1 0 1]
set m_cm     [place_strip pfet_01v8 Xcm 27.0 $p_cy 2 0.5 2 0 1]
set m_np1  [place_nf1 pfet_01v8 Xnp1 30.0 $p_cy 1 0.15 0 1]
set m_np2  [place_nf1 pfet_01v8 Xnp2 32.5 $p_cy 1 0.15 0 1]
set bpx {35.5 38.0 40.5 43.0}
set idx 0
set m_bp {}
foreach px $bpx {
    lappend m_bp [place_nf1 pfet_01v8 Xbp_$idx $px $p_cy 3 0.15 0 1]
    incr idx
}

# --- N row ---
set m_bias [place_nf1 nfet_01v8 Xbias 20.5 $n_cy 2.4 0.8 1 0]
set m_ip   [place_strip nfet_01v8_lvt Xip 23.5 $n_cy 2 0.5 2 1 0]
set m_qp   [place_strip nfet_01v8_lvt Xqp 26.5 $n_cy 2 0.5 2 1 0]
set m_nn1  [place_nf1 nfet_01v8 Xnn1 30.0 $n_cy 4 0.15 1 0]
set m_nn2  [place_nf1 nfet_01v8 Xnn2 32.5 $n_cy 4 0.15 1 0]
set m_dis  [place_nf1 nfet_01v8 Xdis 34.0 $n_cy 0.8 0.8 1 0]
set m_dqs  [place_nf1 nfet_01v8 Xdqs 36.5 $n_cy 0.8 0.8 1 0]
set bnx {38.0 40.5}
set idx 0
set m_bn {}
foreach nx $bnx {
    lappend m_bn [place_nf1 nfet_01v8 Xbn_$idx $nx $n_cy 3 0.15 1 0]
    incr idx
}
set m_ci   [place_strip nfet_01v8 Xci 43.5 $n_cy 3 0.5 2 1 0]
set m_ct   [place_nf1 nfet_01v8 Xct 47.0 $n_cy 3.2 0.8 1 0]

# ============================================================================
# ROUTING v1
# Net assignments (xd0=left, xd1=right):
#  P: master(pb,vdd,g=pb) mirror(vb,vdd,g=pb) cm[mir,vdd,out / g=mir,mir]
#     np1(mid,vdd,g=out) np2(mid,vdd,g=en) bp(vdd,wave,g=mid)x4
#  N: bias(vb,vss,g=vb) ip[vdd,di,vdd/g=ip,in] qp[vdd,dq,vdd/g=qp,qn]
#     nn1(mid,stack,g=out) nn2(stack,vss,g=en) dis(di,vss,g=vb) dqs(dq,vss,g=vb)
#     bn(wave,vss,g=mid)x2 ci[mir,st,out/g=di,dq] ct(st,vss,g=vb)
# ============================================================================

# ---------- supplies ----------
# VDD rail drops (P row, metal1 UP)
foreach {d x0} [list m_master 0 m_mirror 0] {}
# master xd1=vdd, mirror xd1=vdd
paint_rect metal1 [expr {[dict get $m_master xd1] - 0.10}] $p_cy [expr {[dict get $m_master xd1] + 0.10}] 28.20
paint_rect metal1 [expr {[dict get $m_mirror xd1] - 0.10}] $p_cy [expr {[dict get $m_mirror xd1] + 0.10}] 28.20
# cm d1=vdd
set cm_d1 [lindex [dict get $m_cm xd] 1]
paint_rect metal1 [expr {$cm_d1 - 0.10}] $p_cy [expr {$cm_d1 + 0.10}] 28.20
# np1/np2 xd1=vdd
paint_rect metal1 [expr {[dict get $m_np1 xd1] - 0.10}] $p_cy [expr {[dict get $m_np1 xd1] + 0.10}] 28.20
paint_rect metal1 [expr {[dict get $m_np2 xd1] - 0.10}] $p_cy [expr {[dict get $m_np2 xd1] + 0.10}] 28.20
# bp xd0=vdd
foreach d $m_bp {
    paint_rect metal1 [expr {[dict get $d xd0] - 0.10}] $p_cy [expr {[dict get $d xd0] + 0.10}] 28.20
}
# N-VDD spine x=19 + bridge y=8.75 for I/Q d0/d2
paint_rect metal1 18.90 8.75 19.10 28.20
set nvd_br_y 8.75
paint_rect metal2 18.74 [expr {$nvd_br_y - 0.16}] 27.45 [expr {$nvd_br_y + 0.16}]
put_via1 19.00 $nvd_br_y
foreach dx [concat [list [lindex [dict get $m_ip xd] 0] [lindex [dict get $m_ip xd] 2]] \
                 [list [lindex [dict get $m_qp xd] 0] [lindex [dict get $m_qp xd] 2]]] {
    put_via1 $dx $nvd_br_y
}
# VSS rail drops (metal1 DOWN)
paint_rect metal1 [expr {[dict get $m_bias xd1] - 0.10}] 0.80 [expr {[dict get $m_bias xd1] + 0.10}] $n_cy
paint_rect metal1 [expr {[dict get $m_nn2 xd1] - 0.10}] 0.80 [expr {[dict get $m_nn2 xd1] + 0.10}] $n_cy
paint_rect metal1 [expr {[dict get $m_dis xd1] - 0.10}] 0.80 [expr {[dict get $m_dis xd1] + 0.10}] $n_cy
paint_rect metal1 [expr {[dict get $m_dqs xd1] - 0.10}] 0.80 [expr {[dict get $m_dqs xd1] + 0.10}] $n_cy
foreach d $m_bn {
    paint_rect metal1 [expr {[dict get $d xd1] - 0.10}] 0.80 [expr {[dict get $d xd1] + 0.10}] $n_cy
}
paint_rect metal1 [expr {[dict get $m_ct xd1] - 0.10}] 0.80 [expr {[dict get $m_ct xd1] + 0.10}] $n_cy

# ---------- resn routes + pb spine ----------
# resn: xd0=pb (left), xd1=vss (right), xg=vdd. Gate stub UP to VDD rail.
paint_rect metal1 [expr {[dict get $m_resn xg] - 0.10}] [expr {[dict get $m_resn yg] - 0.05}] [expr {[dict get $m_resn xg] + 0.10}] 28.20
# resn source (vss) stub DOWN
paint_rect metal1 [expr {[dict get $m_resn xd1] - 0.10}] 0.80 [expr {[dict get $m_resn xd1] + 0.10}] $n_cy
# resn drain (pb) bridge at N channel to pb spine x=17
put_via1 [dict get $m_resn xd0] $n_cy
paint_rect metal2 1.20 [expr {$n_cy - 0.16}] 17.16 [expr {$n_cy + 0.16}]
paint_rect metal1 16.84 $n_cy 17.16 19.90
put_via1 17.00 $n_cy
put_via1 17.00 19.90
# pb bus + enP/mirP/outP/midP buses (metal2 below P row)
set y_enP 20.50
set y_pb  19.90
set y_mir 19.00
set y_outP 18.10
set y_midP 17.20
paint_rect metal2 16.00 [expr {$y_pb - 0.16}] 25.00 [expr {$y_pb + 0.16}]
paint_rect metal2 30.00 [expr {$y_enP - 0.16}] 35.00 [expr {$y_enP + 0.16}]
paint_rect metal2 25.00 [expr {$y_mir - 0.16}] 46.00 [expr {$y_mir + 0.16}]
paint_rect metal2 27.50 [expr {$y_outP - 0.16}] 44.50 [expr {$y_outP + 0.16}]
paint_rect metal2 28.00 [expr {$y_midP - 0.16}] 44.00 [expr {$y_midP + 0.16}]

# ---------- pb net ----------
# master drain via + bridge to spine 17 + master gate stub to pb bus
put_via1 [dict get $m_master xd0] $p_cy
paint_rect metal2 16.84 [expr {$p_cy - 0.16}] [expr {[dict get $m_master xd0] + 0.16}] [expr {$p_cy + 0.16}]
put_via1 17.00 $p_cy
paint_rect metal1 16.84 19.70 17.16 [expr {$p_cy + 0.10}]
paint_rect metal1 [expr {[dict get $m_master xg] - 0.10}] $y_pb [expr {[dict get $m_master xg] + 0.10}] [expr {[dict get $m_master yg] + 0.05}]
put_via1 [dict get $m_master xg] $y_pb
# mirror gate stub to pb bus
paint_rect metal1 [expr {[dict get $m_mirror xg] - 0.10}] $y_pb [expr {[dict get $m_mirror xg] + 0.10}] [expr {[dict get $m_mirror yg] + 0.05}]
put_via1 [dict get $m_mirror xg] $y_pb

# ---------- vb net (bus y=10.2 x 19..48; mirror drop x=24.8) ----------
set y_vb 10.30
paint_rect metal2 19.00 [expr {$y_vb - 0.16}] 48.00 [expr {$y_vb + 0.16}]
# mirror drain (vb) bridge+drop
put_via1 [dict get $m_mirror xd0] $p_cy
paint_rect metal2 [expr {[dict get $m_mirror xd0] - 0.16}] [expr {$p_cy - 0.16}] 24.96 [expr {$p_cy + 0.16}]
paint_rect metal1 24.70 $y_vb 24.90 $p_cy
put_via1 24.80 $p_cy
put_via1 24.80 $y_vb
# bias: gate stub doubles as drop (x=xg); drain ties via short bridge; top via to vb bus
paint_rect metal1 [expr {[dict get $m_bias xg] - 0.10}] $n_cy [expr {[dict get $m_bias xg] + 0.10}] [expr {$y_vb + 0.14}]
put_via1 [dict get $m_bias xg] $y_vb
put_via1 [dict get $m_bias xd0] $n_cy
paint_rect metal2 [expr {[dict get $m_bias xd0] - 0.16}] [expr {$n_cy - 0.16}] [expr {[dict get $m_bias xg] + 0.16}] [expr {$n_cy + 0.16}]
put_via1 [dict get $m_bias xg] $n_cy
# dis/dqs/ct gate stubs to vb bus
foreach d [list $m_dis $m_dqs $m_ct] {
    paint_rect metal1 [expr {[dict get $d xg] - 0.10}] [expr {[dict get $d yg] - 0.05}] [expr {[dict get $d xg] + 0.10}] [expr {$y_vb + 0.14}]
    put_via1 [dict get $d xg] $y_vb
}

# ---------- N buses (enN/outN/midN) + spines ----------
set y_enN 11.60
set y_outN 12.80
set y_midN 14.00
paint_rect metal2 32.00 [expr {$y_enN - 0.16}] 34.00 [expr {$y_enN + 0.16}]
# (outN bus removed; nn1+Xcq join extended outP bus)
paint_rect metal2 28.00 [expr {$y_midN - 0.16}] 46.00 [expr {$y_midN + 0.16}]
# en spine x=33.5 (P enP bus <-> N enN bus)
paint_rect metal1 33.00 $y_enN 33.20 $y_enP
put_via1 33.10 $y_enN
put_via1 33.10 $y_enP
# np2 gate (en) stub down to enP; nn2 gate (en) stub up to enN
paint_rect metal1 [expr {[dict get $m_np2 xg] - 0.10}] $y_enP [expr {[dict get $m_np2 xg] + 0.10}] [expr {[dict get $m_np2 yg] + 0.05}]
put_via1 [dict get $m_np2 xg] $y_enP
paint_rect metal1 [expr {[dict get $m_nn2 xg] - 0.10}] [expr {[dict get $m_nn2 yg] - 0.05}] [expr {[dict get $m_nn2 xg] + 0.10}] [expr {$y_enN + 0.14}]
put_via1 [dict get $m_nn2 xg] $y_enN

# ---------- out net ----------
# outP: Xco drain via+bridge+drop x=31 (shares x with out spine; avoids midP drop @28.5)
put_via1 [lindex [dict get $m_cm xd] 2] $p_cy
paint_rect metal2 [expr {[lindex [dict get $m_cm xd] 2] - 0.16}] [expr {$p_cy - 0.16}] 31.16 [expr {$p_cy + 0.16}]
paint_rect metal1 30.90 $y_outN 31.10 $p_cy
put_via1 31.00 $p_cy
put_via1 31.00 $y_outP
paint_rect metal1 [expr {[dict get $m_np1 xg] - 0.10}] $y_outP [expr {[dict get $m_np1 xg] + 0.10}] [expr {[dict get $m_np1 yg] + 0.05}]
put_via1 [dict get $m_np1 xg] $y_outP
# out spine merged into outP drop (same x=31); bus vias:
put_via1 31.00 $y_outN
# (31, y_outP) via already placed above
# outN removed: Xcq drain drops directly to extended outP bus
paint_rect metal1 44.34 7.50 44.54 [expr {$y_outP + 0.14}]
put_via1 44.44 $y_outP
paint_rect metal1 [expr {[dict get $m_nn1 xg] - 0.10}] [expr {[dict get $m_nn1 yg] - 0.05}] [expr {[dict get $m_nn1 xg] + 0.10}] [expr {$y_outP + 0.14}]
put_via1 [dict get $m_nn1 xg] $y_outP

# ---------- mid net ----------
# midP: np1/np2 xd0 jog LEFT + bridge + drop x=29 to midP bus
set y_midPb 21.00
foreach d [list $m_np1 $m_np2] {
    set xm [dict get $d xd0]
    paint_rect metal1 [expr {$xm - 0.55}] [expr {$p_cy - 0.10}] [expr {$xm + 0.10}] [expr {$p_cy + 0.10}]
    paint_rect metal1 [expr {$xm - 0.55}] $y_midPb [expr {$xm - 0.35}] [expr {$p_cy + 0.10}]
    put_via1 [expr {$xm - 0.45}] $y_midPb
}
paint_rect metal2 28.34 [expr {$y_midPb - 0.16}] [expr {[dict get $m_np2 xd0] + 0.16}] [expr {$y_midPb + 0.16}]
paint_rect metal1 28.40 $y_midP 28.60 [expr {$y_midPb + 0.14}]
put_via1 28.50 $y_midPb
put_via1 28.50 $y_midP
# midN: nn1 xd0 jog LEFT; drop at jog-via x (no bridge - avoids di/dq collision)
paint_rect metal1 [expr {[dict get $m_nn1 xd0] - 0.55}] [expr {$n_cy - 0.10}] [expr {[dict get $m_nn1 xd0] + 0.10}] [expr {$n_cy + 0.10}]
paint_rect metal1 [expr {[dict get $m_nn1 xd0] - 0.55}] $n_cy [expr {[dict get $m_nn1 xd0] - 0.35}] [expr {$y_midN + 0.14}]
put_via1 [expr {[dict get $m_nn1 xd0] - 0.45}] $y_midN
# bp gates (mid) stubs down to midP bus; bn gates (mid) stubs up to midN bus
foreach d $m_bp {
    paint_rect metal1 [expr {[dict get $d xg] - 0.10}] $y_midP [expr {[dict get $d xg] + 0.10}] [expr {[dict get $d yg] + 0.05}]
    put_via1 [dict get $d xg] $y_midP
}
foreach d $m_bn {
    paint_rect metal1 [expr {[dict get $d xg] - 0.10}] [expr {[dict get $d yg] - 0.05}] [expr {[dict get $d xg] + 0.10}] [expr {$y_midN + 0.14}]
    put_via1 [dict get $d xg] $y_midN
}
# mid spine x=37.2 (midP <-> midN)
paint_rect metal1 41.20 $y_midN 41.40 $y_midP
put_via1 41.30 $y_midN
put_via1 41.30 $y_midP

# ---------- mir net (global bus y_mir; P drop x=25.5; N drop x=44.5) ----------
# Xcm gate0 diode island to d0 (both mir)
set cm_g0 [lindex [dict get $m_cm xg] 0]
set cm_d0 [lindex [dict get $m_cm xd] 0]
paint_rect metal1 [expr {$cm_d0 - 0.15}] [expr {[dict get $m_cm yg] - 0.08}] [expr {$cm_g0 + 0.10}] [expr {[dict get $m_cm yg] + 0.13}]
paint_rect metal1 [expr {$cm_d0 - 0.15}] [expr {[dict get $m_cm yg] + 0.02}] $cm_d0 [expr {$p_cy + 0.10}]
# Xco gate stub to mir bus
set cm_g1 [lindex [dict get $m_cm xg] 1]
paint_rect metal1 [expr {$cm_g1 - 0.10}] $y_mir [expr {$cm_g1 + 0.10}] [expr {[dict get $m_cm yg] + 0.05}]
put_via1 $cm_g1 $y_mir
# P mir bridge (cm d0) + drop x=25.5
put_via1 $cm_d0 $p_cy
paint_rect metal2 25.34 [expr {$p_cy - 0.16}] [expr {$cm_d0 + 0.16}] [expr {$p_cy + 0.16}]
paint_rect metal1 25.34 $y_mir 25.66 $p_cy
put_via1 25.50 $p_cy
put_via1 25.50 $y_mir
# N mir: ci d0 pad merges directly into metal1 drop at same x (no bridge needed)
paint_rect metal1 42.45 $n_cy 42.65 [expr {$y_mir + 0.14}]
put_via1 42.55 $y_mir

# ---------- di/dq nets (FIXED: bridges in clear zones below diffusion pads) ----------
set y_di 5.00
set y_dq 6.00
# di taps: ip d1 + dis drain + ci gate(di); stubs run pad -> y_di, via in clear
set ip_d1 [lindex [dict get $m_ip xd] 1]
paint_rect metal1 [expr {$ip_d1 - 0.10}] $y_di [expr {$ip_d1 + 0.10}] 8.25
put_via1 $ip_d1 $y_di
set dis_dr [dict get $m_dis xd0]
paint_rect metal1 [expr {$dis_dr - 0.10}] $y_di [expr {$dis_dr + 0.10}] 8.25
put_via1 $dis_dr $y_di
set ci_gdi [lindex [dict get $m_ci xg] 0]
paint_rect metal1 [expr {$ci_gdi - 0.10}] $y_di [expr {$ci_gdi + 0.10}] 9.95
put_via1 43.02 $y_di
paint_rect metal2 23.30 [expr {$y_di - 0.16}] 43.30 [expr {$y_di + 0.16}]
# dq taps: qp d1 + dqs drain + ci gate(dq); stubs run pad -> y_dq, via in clear
set qp_d1 [lindex [dict get $m_qp xd] 1]
paint_rect metal1 [expr {$qp_d1 - 0.10}] $y_dq [expr {$qp_d1 + 0.10}] 7.75
put_via1 $qp_d1 $y_dq
set dqs_dr [dict get $m_dqs xd0]
paint_rect metal1 [expr {$dqs_dr - 0.10}] $y_dq [expr {$dqs_dr + 0.10}] 7.75
put_via1 $dqs_dr $y_dq
set ci_gdq [lindex [dict get $m_ci xg] 1]
paint_rect metal1 [expr {$ci_gdq - 0.10}] $y_dq [expr {$ci_gdq + 0.10}] 9.89
put_via1 43.98 $y_dq
paint_rect metal2 26.34 [expr {$y_dq - 0.16}] 44.45 [expr {$y_dq + 0.16}]

# ---------- st/stack (local metal1) ----------
# st: ci d1 pad merges with metal1 drop at same x down to y=5.5 bridge
# (drop [43.42-43.64], via at x=43.54: clears di gate stub by >=0.145 um and
# dq gate stub/via by >=0.155/0.22 um; drop still overlaps d1 diffusion pad)
paint_rect metal1 43.42 5.50 43.64 6.70
paint_rect metal2 43.24 5.34 46.62 5.66
put_via1 43.54 5.50
paint_rect metal1 46.30 5.30 46.60 7.30
put_via1 [dict get $m_ct xd0] 5.50
# stack: nn1 xd1 + nn2 xd0 pure-metal1 link
paint_rect metal1 [expr {[dict get $m_nn1 xd1] - 0.10}] [expr {$n_cy - 0.10}] [expr {[dict get $m_nn2 xd0] + 0.10}] [expr {$n_cy + 0.10}]

# ---------- wave net (P bridge + N bridge y=6.5 + drop x=45) ----------
foreach d $m_bp {
    set xo [dict get $d xd1]
    paint_rect metal1 [expr {$xo - 0.10}] [expr {$p_cy - 0.10}] [expr {$xo + 0.55}] [expr {$p_cy + 0.10}]
    put_via1 [expr {$xo + 0.45}] $p_cy
}
paint_rect metal2 [expr {[dict get [lindex $m_bp 0] xd1] - 0.16}] [expr {$p_cy - 0.16}] 45.26 [expr {$p_cy + 0.16}]
paint_rect metal1 44.85 4.85 45.15 [expr {$p_cy + 0.10}]
put_via1 45.00 $p_cy
put_via1 45.00 5.00
# N wave: bn xd0 jog LEFT + vertical links to y=6.5 bridge
set y_wvN 6.50
foreach d $m_bn {
    set xo [dict get $d xd0]
    paint_rect metal1 [expr {$xo - 0.30}] [expr {$n_cy - 0.10}] [expr {$xo + 0.10}] [expr {$n_cy + 0.10}]
    paint_rect metal1 [expr {$xo - 0.30}] $y_wvN [expr {$xo - 0.10}] [expr {$n_cy + 0.10}]
    put_via1 [expr {$xo - 0.20}] $y_wvN
}
paint_rect metal2 37.00 [expr {$y_wvN - 0.16}] 45.26 [expr {$y_wvN + 0.16}]
put_via1 45.00 $y_wvN

# ---------- input islands + ports ----------
foreach {nm gx} [list ip 23.105 in 23.895 qp 26.105 qn 26.895] {
    paint_rect metal1 [expr {$gx - 0.10}] 9.175 [expr {$gx + 0.10}] 11.14
    put_via1 $gx 11.00
    paint_rect metal2 [expr {$gx - 0.30}] 10.84 [expr {$gx + 0.30}] 11.16
}
# ---------- ports ----------
put_port ip metal2 22.805 10.84 23.405 11.16 1
put_port in metal2 23.595 10.84 24.195 11.16 2
put_port qp metal2 25.805 10.84 26.405 11.16 3
put_port qn metal2 26.595 10.84 27.195 11.16 4
put_port en metal2 32.00 [expr {$y_enN - 0.16}] 32.80 [expr {$y_enN + 0.16}] 5
put_port vb metal2 19.00 [expr {$y_vb - 0.16}] 19.80 [expr {$y_vb + 0.16}] 6
paint_rect metal2 44.60 4.84 45.40 5.16
put_port wave metal2 44.60 4.84 45.40 5.16 7
put_port vdd metal1 0.00 28.00 0.80 28.80 8
put_port vss metal1 0.00 0.20 0.80 1.00 9

save ps_det2f.mag
drc style drc(full)
drc check
drc catchup
puts "=== ps_det2f DRC ==="
drc count total
select top cell
foreach {why boxes} [drc listall why] {
    puts "  DET_DRC ([llength $boxes]): $why | sample=[lindex $boxes 0]"
}

extract all
ext2spice lvs
ext2spice hierarchy off
ext2spice subcircuit top on
ext2spice -o ps_det2f_lvs.spice
ext2spice hierarchy on
ext2spice cthresh 0
ext2spice rthresh 0
ext2spice -o ps_det2f_pex.spice

close $::netlog
gds write ps_det2f.gds
