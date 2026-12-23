# ============================================================================
# W4 A3: phase_sense_dff_v2 — TRUE rising-edge master-slave DFF sampler.
# 7-FET diff sense front-end + master CINV (transparent clk=0) + master
# latch + slave CINV (transparent clk=1) + slave latch + q/qn buffers.
# 27 FETs. Positional pin order: ip in clk vbias q qn vdd vss.
# Routing discipline (measured gencell M1 + calibrated W3 idioms):
#  R1 gate stubs: M1 (xg+-0.10, gate-zone only, INTO pad, never into
#     diffusion M1): P 8.00..TOP[w] (w4:8.95 w2:9.95 w1:10.45);
#     N BOT[w]..6.70 (w4:6.03 w2:5.03 w2.4:5.25 w1:4.53 w0.5:4.30).
#  R2 diffusion taps: M1 jog overlapping gencell M1 + STACKED via1+via2
#     at same (x,y) + M2 island covering surround + M3 to trunk.
#     via_x centered on gencell piece (xd0); N w0.5/w1: gate_x-0.50.
#  R3 VDD/VSS: M1 drops in clear field to rails.
#  R4 M2 horizontals (one y per net, gaps >=0.19); M3 verticals (0.40,
#     gaps >=0.30, y-disjoint colinear OK); M3 may cross M1/M2 w/o via.
# Net->M2-track map:
#   clk 1.60 | clkn 1.10 | tail_s 4.00 | dq 7.20 | di 8.00 | sout 7.70 |
#   mm 5.24 | mm-up 8.70 | mmb 5.80 | ss 6.70 | ss-up 7.95 | q 5.95 |
#   qn 7.40 | mm_a 11.90 | ss_a 11.90 | clkn-br 9.60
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
    set pad [expr {$is_pfet ? 0.49 : 0.285}]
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
proc m2trunk {y x1 x2} {
    paint_rect metal2 $x1 [expr {$y - 0.16}] $x2 [expr {$y + 0.16}]
}
proc m3vert {x y1 y2} {
    paint_rect metal3 [expr {$x - 0.20}] $y1 [expr {$x + 0.20}] $y2
}

# ============================================================================
cellname create phase_sense_dff_v2
load phase_sense_dff_v2

set W 38.0
set H 15.0

paint_rect nwell 0.00 6.50 $W $H

paint_rect metal1 0.00 13.90 $W 14.70
paint_rect nsd    0.50 14.05 37.50 14.55
paint_rect li     0.60 14.10 37.40 14.50
for {set tx 1.0} {$tx <= 37.01} {set tx [expr {$tx + 1.0}]} {
    paint_rect nsc  [expr {$tx - 0.085}] 14.215 [expr {$tx + 0.085}] 14.385
    box values [expr {$tx - 0.085}]um 14.215um [expr {$tx + 0.085}]um 14.385um
    sky130::mcon_draw horz
}
paint_rect metal1 0.00 0.20 $W 1.00
paint_rect psd    0.50 0.35 37.50 0.85
paint_rect li     0.60 0.40 37.40 0.80
for {set tx 1.0} {$tx <= 37.01} {set tx [expr {$tx + 1.0}]} {
    paint_rect psc  [expr {$tx - 0.085}] 0.515 [expr {$tx + 0.085}] 0.685
    box values [expr {$tx - 0.085}]um 0.515um [expr {$tx + 0.085}]um 0.685um
    sky130::mcon_draw horz
}

set p_cy 11.00
set n_cy 4.00
set y_nt 6.60

# --- P row ---
set m_c1  [place_nf1 pfet_01v8 Xcm1    2.0 $p_cy 2 0.5  0 1]
set m_c2  [place_nf1 pfet_01v8 Xcm2    4.6 $p_cy 2 0.5  0 1]
set m_se1 [place_nf1 pfet_01v8 Xse1    7.2 $p_cy 2 0.15 0 1]
set m_mpt [place_nf1 pfet_01v8 Xmpt    9.8 $p_cy 4 0.15 0 1]
set m_mpm [place_nf1 pfet_01v8 Xmpm   12.4 $p_cy 4 0.15 0 1]
set m_ckp [place_nf1 pfet_01v8 Xckp   15.0 $p_cy 1 0.15 0 1]
set m_mfp [place_nf1 pfet_01v8 Xmfp   17.6 $p_cy 4 0.15 0 1]
set m_mwp [place_nf1 pfet_01v8 Xmwp   20.2 $p_cy 1 0.5  0 1]
set m_spt [place_nf1 pfet_01v8 Xspt   22.8 $p_cy 4 0.15 0 1]
set m_spm [place_nf1 pfet_01v8 Xspm   25.4 $p_cy 4 0.15 0 1]
set m_sfp [place_nf1 pfet_01v8 Xsfp   28.0 $p_cy 4 0.15 0 1]
set m_swp [place_nf1 pfet_01v8 Xswp   30.6 $p_cy 1 0.5  0 1]
set m_qnp [place_nf1 pfet_01v8 Xqnp   33.2 $p_cy 4 0.15 0 1]
# --- N row ---
set m_d1  [place_nf1 nfet_01v8 Xdi1    2.0 $n_cy 2 0.5  1 0]
set m_d2  [place_nf1 nfet_01v8 Xdi2    4.6 $n_cy 2 0.5  1 0]
set m_dt  [place_nf1 nfet_01v8 Xdt     7.2 $n_cy 2.4 0.8 1 0]
set m_se2 [place_nf1 nfet_01v8 Xse2    9.8 $n_cy 1 0.15 1 0]
set m_mnm [place_nf1 nfet_01v8 Xmnm   12.4 $n_cy 2 0.15 1 0]
set m_mnb [place_nf1 nfet_01v8 Xmnb   15.0 $n_cy 4 0.15 1 0]
set m_ckn [place_nf1 nfet_01v8 Xckn   17.6 $n_cy 0.5 0.15 1 0]
set m_mfn [place_nf1 nfet_01v8 Xmfn   20.2 $n_cy 2 0.15 1 0]
set m_mwn [place_nf1 nfet_01v8 Xmwn   22.8 $n_cy 0.5 0.5 1 0]
set m_snm [place_nf1 nfet_01v8 Xsnm   25.4 $n_cy 2 0.15 1 0]
set m_snb [place_nf1 nfet_01v8 Xsnb   28.0 $n_cy 4 0.15 1 0]
set m_sfn [place_nf1 nfet_01v8 Xsfn   30.6 $n_cy 2 0.15 1 0]
set m_swn [place_nf1 nfet_01v8 Xswn   33.2 $n_cy 0.5 0.5 1 0]
set m_qnn [place_nf1 nfet_01v8 Xqnn   35.8 $n_cy 2 0.15 1 0]

# ---------- supplies ----------
foreach d [list $m_c1 $m_c2 $m_se1 $m_mpt $m_ckp $m_mfp $m_mwp $m_spt $m_sfp $m_swp $m_qnp] {
    set xd1 [dict get $d xd1]
    set wtop [expr {$p_cy + ([dict get $d yt] - $p_cy) + 0.18}]
    paint_rect metal1 [expr {$xd1 - 0.10}] $wtop [expr {$xd1 + 0.10}] 13.90
}
foreach d [list $m_dt $m_se2 $m_mnb $m_ckn $m_mfn $m_mwn $m_snb $m_sfn $m_swn $m_qnn] {
    set xd1 [dict get $d xd1]
    set wbot [expr {$n_cy - ($n_cy - [dict get $d yb]) - 0.155}]
    paint_rect metal1 [expr {$xd1 - 0.10}] 1.00 [expr {$xd1 + 0.10}] $wbot
}

# ---------- M2 trunks ----------
m2trunk 1.60 0.0 $W      ;# clk bus
m2trunk 1.10 0.0 $W      ;# clkn bus
m2trunk 4.00 1.00 7.60   ;# tail_s
m2trunk 7.20 3.50 10.90  ;# dq
m2trunk 8.00 1.00 5.00   ;# di bridge
m2trunk 7.70 6.60 13.20  ;# sout
m2trunk 5.24 11.50 23.50 ;# mm
m2trunk 8.70 11.60 19.85 ;# mm upper (P-drain side)
m2trunk 5.80 16.50 26.50 ;# mmb
m2trunk 6.70 24.50 31.85 ;# ss
m2trunk 7.95 24.00 31.00 ;# ss upper (P-drain side)
m2trunk 5.95 26.90 36.45 ;# q
m2trunk 7.40 32.30 36.40 ;# qn
m2trunk 11.90 8.87 13.31 ;# mm_a bridge
m2trunk 11.90 21.89 26.31 ;# ss_a bridge
m2trunk 9.60 9.60 23.00  ;# clkn bridge (P-gate side)

# ============================================================================
# TAPS (stacked via1+via2 at same x,y; islands cover surround+margin)
# ============================================================================
# --- tail_s M1 links ---
paint_rect metal1 2.10 3.90 2.67 4.10
paint_rect metal1 4.85 3.90 6.80 4.10
put_via1 2.57 $n_cy
put_via1 5.17 $n_cy
# --- mm_b M1 link ---
paint_rect metal1 12.50 3.90 14.90 4.10
# --- ss_b M1 link ---
paint_rect metal1 25.50 3.90 27.90 4.10

# --- di net: d1.xd0 + c1/c2 gates ---
paint_rect metal1 1.13 3.90 1.88 4.10
paint_rect metal1 1.50 4.05 1.70 4.55
put_via1 1.60 4.50
put_via2 1.60 4.50
paint_rect metal2 1.40 4.30 1.80 4.70
m3vert 1.60 4.50 11.00
put_via2 1.60 8.00
put_via2 1.60 11.00
paint_rect metal1 1.00 10.80 1.95 11.10
put_via1 1.60 $p_cy
put_via2 1.60 $p_cy
paint_rect metal2 1.00 10.80 1.95 11.20
# c1 gate (P w2 @2.0, di): stub + island + M3 @1.80 to di bridge
paint_rect metal1 1.90 8.00 2.10 9.95
put_via1 2.00 9.80
put_via2 1.80 9.80
paint_rect metal2 1.60 9.50 2.30 10.10
m3vert 1.80 9.80 8.00
put_via2 1.80 8.00
# c2 gate (P w2 @4.6, di): stub + island + M3 @4.80 to di bridge
paint_rect metal1 4.50 8.00 4.70 9.95
put_via1 4.60 9.80
put_via2 4.80 9.80
paint_rect metal2 4.30 9.50 5.05 10.10
m3vert 4.80 9.80 8.00
put_via2 4.80 8.00
# ip: d1 gate (N w2 @2.0) stub + island only
paint_rect metal1 1.90 5.03 2.10 6.70
put_via1 2.0 $y_nt
paint_rect metal2 1.70 6.40 2.30 6.80
# in: d2 gate (N w2 @4.6)
paint_rect metal1 4.50 5.03 4.70 6.70
put_via1 4.65 $y_nt
paint_rect metal2 4.50 6.40 5.00 6.80
# vbias: dt gate (N w2.4 @7.2)
paint_rect metal1 7.10 5.25 7.30 6.70
put_via1 7.2 $y_nt
paint_rect metal2 6.90 6.40 7.50 6.80

# --- dq net ---
paint_rect metal1 3.98 4.00 4.18 4.72
put_via1 4.08 4.72
put_via2 4.08 4.72
paint_rect metal2 3.90 4.50 4.30 4.95
m3vert 4.08 4.72 11.00
put_via2 4.08 7.20
put_via2 4.08 11.00
paint_rect metal1 3.73 10.80 4.48 11.10
put_via1 4.05 $p_cy
put_via2 4.05 $p_cy
paint_rect metal2 3.60 10.80 4.48 11.20
m3vert 4.05 7.20 11.00
put_via2 4.05 7.20
# se1 gate (P w2 @7.2, dq): stub + island + M3 @7.35 to dq trunk
paint_rect metal1 7.10 8.00 7.30 9.95
put_via1 7.20 9.80
put_via2 7.35 9.80
paint_rect metal2 6.90 9.50 7.60 10.10
m3vert 7.35 9.80 7.20
put_via2 7.35 7.20
# se2 gate (N w1 @9.8, dq): island + M2 jog east + M3 @10.55 to dq trunk
paint_rect metal1 9.70 4.53 9.90 6.70
put_via1 9.80 $y_nt
paint_rect metal2 9.50 6.40 10.10 6.80
paint_rect metal2 10.10 6.40 10.90 6.80
m3vert 10.55 6.60 7.20
put_via2 10.55 6.60
put_via2 10.55 7.20

# --- sout net ---
paint_rect metal1 6.60 10.80 7.00 11.10
put_via1 6.79 $p_cy
put_via2 6.60 $p_cy
paint_rect metal2 6.40 10.80 7.00 11.20
m3vert 6.60 7.70 11.00
put_via2 6.60 7.70
paint_rect metal1 8.75 3.90 9.65 4.10
put_via1 9.00 $n_cy
put_via2 9.00 $n_cy
paint_rect metal2 8.75 3.80 9.50 4.20
m3vert 9.00 4.00 7.70
put_via2 9.00 7.70
# mpm gate (P w4 @12.4, sout): wide stub + stacked vias @12.60 + M3 to sout
paint_rect metal1 12.20 8.00 12.85 8.95
put_via1 12.60 8.15
put_via2 12.60 8.15
paint_rect metal2 12.40 7.80 12.80 8.00
# mnm gate (N w2 @12.4, sout): shared M3 @12.60 to sout trunk
paint_rect metal1 12.30 5.03 12.50 6.70
put_via1 12.40 $y_nt
paint_rect metal2 12.10 6.40 12.85 6.80
m3vert 12.60 6.60 8.35
put_via2 12.60 6.60
put_via2 12.60 7.70
put_via2 12.60 8.20

# --- mm_a: mpt.xd0 + mpm.xd1 -> bridge @11.90 ---
paint_rect metal1 8.93 10.80 9.68 11.10
put_via1 9.03 $p_cy
put_via2 9.03 $p_cy
paint_rect metal2 8.87 10.80 9.19 11.20
paint_rect metal1 12.52 10.80 13.17 11.10
put_via1 13.07 $p_cy
put_via2 13.07 $p_cy
paint_rect metal2 12.91 10.80 13.23 11.20
m3vert 9.03 11.00 11.90
put_via2 9.03 11.90
m3vert 13.07 11.00 11.90
put_via2 13.07 11.90

# --- mm net ---
paint_rect metal1 11.90 10.80 12.10 11.10
put_via1 12.00 $p_cy
put_via2 11.80 $p_cy
paint_rect metal2 11.55 10.80 12.15 11.20
m3vert 11.80 8.70 11.00
put_via2 11.80 8.70
paint_rect metal1 11.80 3.90 12.15 4.10
put_via1 12.00 $n_cy
put_via2 11.80 $n_cy
paint_rect metal2 11.55 3.80 12.20 4.20
m3vert 11.80 4.00 8.70
put_via2 11.80 4.00
put_via2 11.80 5.24
put_via2 11.80 8.70
# mfp gate (P w4 @17.6, mm): stub + island merged into mm-up trunk
paint_rect metal1 17.40 8.00 17.80 8.95
put_via1 17.60 8.75
paint_rect metal2 17.45 8.60 17.75 8.90
# mfn gate (N w2 @20.2, mm)
paint_rect metal1 20.10 5.03 20.30 6.70
put_via1 20.20 $y_nt
paint_rect metal2 19.90 6.40 20.70 6.80
m3vert 20.45 6.60 5.24
put_via2 20.45 6.60
put_via2 20.45 5.24
# mwp drain (P w1 @20.2, mm)
paint_rect metal1 19.40 10.80 19.85 11.10
put_via1 19.65 $p_cy
put_via2 19.65 $p_cy
paint_rect metal2 19.40 10.80 20.00 11.20
m3vert 19.65 11.00 8.70
put_via2 19.65 8.70
# mwn drain (N w0.5 @22.8, mm): stacked @22.30 (pad rule)
paint_rect metal1 22.10 3.90 22.75 4.10
put_via1 22.30 $n_cy
put_via2 22.30 $n_cy
paint_rect metal2 22.10 3.80 22.60 4.20
m3vert 22.30 4.00 5.24
put_via2 22.30 4.00
put_via2 22.30 5.24

# --- mmb net ---
paint_rect metal1 16.95 10.80 17.55 11.10
put_via1 17.30 $p_cy
put_via2 17.30 $p_cy
paint_rect metal2 16.90 10.80 17.50 11.20
m3vert 17.30 5.80 11.00
put_via2 17.30 5.80
paint_rect metal1 19.65 3.90 20.05 4.10
put_via1 19.85 $n_cy
put_via2 19.65 $n_cy
paint_rect metal2 19.40 3.80 20.05 4.20
m3vert 19.65 4.00 5.80
put_via2 19.65 4.00
put_via2 19.65 5.80
# mwp gate (P w1 @20.2, mmb): stub + island + M2 jog east + M3 @21.50
paint_rect metal1 20.10 8.00 20.30 10.45
put_via1 20.20 8.20
paint_rect metal2 20.05 8.05 20.65 8.35
paint_rect metal2 20.65 8.05 21.70 8.35
m3vert 21.50 8.20 5.80
put_via2 21.50 8.20
put_via2 21.50 5.80
# mwn gate (N w0.5 @22.8, mmb): stub + island + M3 @23.05 to mmb
paint_rect metal1 22.60 4.30 23.00 6.70
put_via1 22.80 $y_nt
paint_rect metal2 22.50 6.40 23.30 6.80
m3vert 23.05 6.60 5.80
put_via2 23.05 6.60
put_via2 23.05 5.80
# spm gate (P w4 @25.4, mmb) + snm gate (N w2 @25.4, mmb): stacked @25.75
paint_rect metal1 25.30 8.00 25.90 8.95
put_via1 25.75 8.45
put_via2 25.75 8.45
paint_rect metal2 25.45 8.30 26.05 8.60
paint_rect metal1 25.30 5.03 25.90 7.25
put_via1 25.75 7.25
put_via2 25.75 7.25
paint_rect metal2 25.10 7.10 26.00 7.40
m3vert 25.75 5.80 8.45
put_via2 25.75 5.80

# --- ss_a: spt.xd0 + spm.xd1 -> bridge @11.90 ---
paint_rect metal1 22.20 10.80 22.70 11.10
put_via1 22.40 $p_cy
put_via2 22.40 $p_cy
paint_rect metal2 22.20 10.80 22.70 11.20
paint_rect metal1 25.52 10.80 26.30 11.10
put_via1 26.07 $p_cy
put_via2 26.07 $p_cy
paint_rect metal2 25.85 10.80 26.30 11.20
m3vert 22.40 11.00 11.90
put_via2 22.40 11.90
m3vert 26.07 11.00 11.90
put_via2 26.07 11.90

# --- ss net ---
paint_rect metal1 24.80 10.80 25.20 11.10
put_via1 25.00 $p_cy
put_via2 25.00 $p_cy
paint_rect metal2 24.80 10.80 25.20 11.20
m3vert 25.00 11.00 7.95
put_via2 25.00 7.95
paint_rect metal1 24.80 3.90 25.20 4.10
put_via1 25.00 $n_cy
put_via2 25.00 $n_cy
paint_rect metal2 24.80 3.80 25.20 4.20
m3vert 25.00 4.00 7.95
put_via2 25.00 4.00
put_via2 25.00 6.70
put_via2 25.00 7.95
# sfp gate (P w4 @28.0, ss): stub + via1 + island merged into ss-up trunk
paint_rect metal1 27.90 8.00 28.10 8.95
put_via1 28.00 8.20
paint_rect metal2 27.85 8.05 28.15 8.35
# sfn gate (N w2 @30.6, ss): island merged into ss trunk (same net)
paint_rect metal1 30.50 5.03 30.70 6.60
put_via1 30.60 $y_nt
paint_rect metal2 30.30 6.40 30.90 6.80
# swp drain (P w1 @30.6, ss)
paint_rect metal1 29.85 10.80 30.25 11.10
put_via1 30.05 $p_cy
put_via2 30.05 $p_cy
paint_rect metal2 29.85 10.80 30.25 11.20
m3vert 30.05 11.00 7.95
put_via2 30.05 7.95
# swn drain (N w0.5 @33.2, ss): M1 link west + stacked vias + M3 @31.60
paint_rect metal1 31.10 3.90 33.00 4.10
put_via1 31.60 $n_cy
put_via2 31.60 $n_cy
paint_rect metal2 31.15 3.80 31.85 4.20
m3vert 31.60 4.00 6.70
put_via2 31.60 4.00
put_via2 31.60 6.70

# --- q net (trunk @5.95): redundant wide bridge over sfp drain tap ---
paint_rect metal1 27.50 10.70 27.95 11.20
paint_rect metal1 27.60 10.80 27.95 11.10
put_via1 27.78 $p_cy
paint_rect metal2 27.60 10.80 27.95 11.20
paint_rect metal2 26.90 10.80 27.60 11.20
m3vert 27.10 5.95 11.00
put_via2 27.10 5.95
put_via2 27.10 11.00
paint_rect metal1 30.05 3.90 30.45 4.10
put_via1 30.25 $n_cy
put_via2 30.05 $n_cy
paint_rect metal2 29.85 3.80 30.45 4.20
m3vert 30.05 4.00 5.95
put_via2 30.05 4.00
put_via2 30.05 5.95
# swp gate (P w1 @30.6, q)
paint_rect metal1 30.50 8.00 30.70 10.45
put_via1 30.60 8.45
put_via2 30.85 8.45
paint_rect metal2 30.45 8.30 31.10 8.60
m3vert 30.85 8.45 5.95
put_via2 30.85 5.95
# swn gate (N w0.5 @33.2, q)
paint_rect metal1 33.10 4.30 33.30 6.60
put_via1 33.20 $y_nt
paint_rect metal2 32.90 6.40 33.50 6.80
m3vert 33.20 6.60 5.95
put_via2 33.20 6.60
put_via2 33.20 5.95
# qnp gate (P w4 @33.2, q)
paint_rect metal1 33.10 8.00 33.30 8.95
put_via1 33.20 8.80
put_via2 33.20 8.80
paint_rect metal2 33.05 8.60 33.35 9.00
m3vert 33.20 8.80 5.95
put_via2 33.20 5.95
# qnn gate (N w2 @35.8, q): stacked @36.20
paint_rect metal1 35.70 5.03 36.30 6.70
put_via1 36.20 $y_nt
put_via2 36.20 $y_nt
paint_rect metal2 35.50 6.40 36.40 6.80
m3vert 36.20 6.60 5.95
put_via2 36.20 5.95

# --- qn net ---
paint_rect metal1 32.20 10.80 33.05 11.10
put_via1 32.45 $p_cy
put_via2 32.45 $p_cy
paint_rect metal2 32.20 10.80 33.05 11.20
m3vert 32.45 11.00 7.40
put_via2 32.45 7.40
paint_rect metal1 35.20 3.90 35.65 4.10
put_via1 35.45 $n_cy
put_via2 35.45 $n_cy
paint_rect metal2 35.25 3.80 35.65 4.20
m3vert 35.45 4.00 7.40
put_via2 35.45 4.00
put_via2 35.45 7.40

# --- clk net: mpt/ckp gates (P) + ckn/snb gates (N) -> bus @1.60 ---
paint_rect metal1 9.70 8.00 9.90 8.95
put_via1 9.80 8.80
put_via2 9.80 8.80
paint_rect metal2 9.65 8.60 9.95 9.00
m3vert 9.80 8.80 1.60
put_via2 9.80 1.60
paint_rect metal1 14.90 8.00 15.50 10.45
put_via1 15.35 10.30
put_via2 15.35 10.30
paint_rect metal2 15.05 10.00 15.65 10.60
m3vert 15.35 10.30 1.60
put_via2 15.35 1.60
paint_rect metal1 17.50 4.30 18.20 6.70
put_via1 18.05 $y_nt
put_via2 18.05 $y_nt
paint_rect metal2 17.30 6.40 18.30 6.80
m3vert 18.05 6.60 1.60
put_via2 18.05 1.60
paint_rect metal1 27.90 6.03 28.10 7.25
put_via1 28.00 7.25
put_via2 28.00 7.25
paint_rect metal2 27.70 7.05 28.30 7.35
m3vert 28.00 7.25 1.60
put_via2 28.00 1.60

# --- clkn net: ckp/ckn drains + mnb gate (N) + spt gate (P) -> bus @1.10 ---
paint_rect metal1 14.35 10.80 14.85 11.10
put_via1 14.60 $p_cy
put_via2 14.60 $p_cy
paint_rect metal2 14.30 10.80 14.90 11.20
m3vert 14.60 11.00 1.10
put_via2 14.60 9.60
put_via2 14.60 1.10
paint_rect metal1 16.90 3.90 17.55 4.10
put_via1 17.10 $n_cy
put_via2 17.10 $n_cy
paint_rect metal2 16.90 3.80 17.50 4.20
m3vert 17.10 4.00 1.10
put_via2 17.10 1.10
# mnb gate (N w4 @15.0, clkn): stub + island + M2 jog east + M3 @16.10
paint_rect metal1 14.90 6.03 15.10 6.70
put_via1 15.00 $y_nt
paint_rect metal2 14.70 6.40 15.30 6.80
paint_rect metal2 15.30 6.40 16.35 6.80
m3vert 16.10 6.60 1.10
put_via2 16.10 6.60
put_via2 16.10 1.10
# mwn drain N-side moved: stacked @22.30 (see mm net section)
# spt gate (P w4 @22.8, clkn)
paint_rect metal1 22.70 8.00 22.90 8.95
put_via1 22.80 8.80
put_via2 22.80 8.80
paint_rect metal2 22.65 8.60 22.95 9.00
m3vert 22.80 8.80 9.60
put_via2 22.80 9.60

# ---------- ports (order MUST match ref: ip in clk vbias q qn vdd vss) ----------
put_port ip metal2 1.70 6.40 2.30 6.80 1
put_port in metal2 4.50 6.40 5.00 6.80 2
put_port clk metal2 13.00 1.44 14.00 1.76 3
put_port vbias metal2 6.90 6.40 7.50 6.80 4
put_port q metal2 35.60 5.79 36.20 6.11 5
put_port qn metal2 35.60 7.24 36.20 7.56 6
put_port vdd metal1 0.00 13.90 0.80 14.70 7
put_port vss metal1 0.00 0.20 0.80 1.00 8

save phase_sense_dff_v2.mag
drc style drc(full)
drc check
drc catchup
puts "=== phase_sense_dff_v2 DRC ==="
drc count total
select top cell
set ::dbf [open "drc_v2_boxes.log" w]
foreach {why boxes} [drc listall why] {
    puts "  DFFV2_DRC ([llength $boxes]): $why | sample=[lindex $boxes 0]"
    puts $::dbf "RULE: $why N=[llength $boxes]"
    foreach b $boxes { puts $::dbf "  $b" }
}
close $::dbf

extract all
ext2spice lvs
ext2spice hierarchy off
ext2spice subcircuit top on
ext2spice -o phase_sense_dff_v2_lvs.spice
ext2spice hierarchy on
ext2spice cthresh 0
ext2spice rthresh 0
ext2spice -o phase_sense_dff_v2_pex.spice

gds write phase_sense_dff_v2.gds
