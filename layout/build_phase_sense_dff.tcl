# ============================================================================
# W3 A1: phase_sense_dff — differential phase comparator + clocked-inverter
# static-latch DFF readout. Matches layout/target_tile2x2_lvs.spice
# (phase_sense_dff: 7-FET sense + 4-FET CINV + 4-FET latch + 4-FET q/qn = 21 inst).
# All nf=1 (qbuf lesson), 2.6 um pitch, P row cy=11 / N row cy=4.
# Routing rules (calibrated from measured gencell M1 + qbuf/det2f signoff):
#  R1 gate stubs: short M1 in gate zone only (never into diffusion y-range).
#  R2 diffusion taps: M1 jog (<=0.55) at channel y + via (dodges 0.44 same-finger
#     clash, qbuf idiom); via enclosure clears neighbor pads by >=0.48.
#  R3 VDD/VSS: M1 drops in clear field to rails (qbuf idiom).
#  R4 M2 does all distance; different-net M2 gaps >=0.5 target (>=0.14 min).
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
    # Calibrated 2026-12-07 from GDS: gencell bbox asymmetry puts NFET
    # channels +0.155 high and PFET channels -0.18 low vs naive pad math.
    # Compensate here so the channel lands exactly at requested (cx, cy).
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

# ============================================================================
cellname create phase_sense_dff
load phase_sense_dff

paint_rect nwell 0.00 6.50 30.00 15.00

paint_rect metal1 0.00 13.90 30.00 14.70
paint_rect nsd    0.50 14.05 29.50 14.55
paint_rect li     0.60 14.10 29.40 14.50
for {set tx 1.0} {$tx <= 29.01} {set tx [expr {$tx + 1.0}]} {
    paint_rect nsc  [expr {$tx - 0.085}] 14.215 [expr {$tx + 0.085}] 14.385
    box values [expr {$tx - 0.085}]um 14.215um [expr {$tx + 0.085}]um 14.385um
    sky130::mcon_draw horz
}
paint_rect metal1 0.00 0.20 30.00 1.00
paint_rect psd    0.50 0.35 29.50 0.85
paint_rect li     0.60 0.40 29.40 0.80
for {set tx 1.0} {$tx <= 29.01} {set tx [expr {$tx + 1.0}]} {
    paint_rect psc  [expr {$tx - 0.085}] 0.515 [expr {$tx + 0.085}] 0.685
    box values [expr {$tx - 0.085}]um 0.515um [expr {$tx + 0.085}]um 0.685um
    sky130::mcon_draw horz
}

set p_cy 11.00
set n_cy 4.00
set y_nt 6.60
set y_pt 8.00

# --- P row (topc=0 botc=1): xd0=signal, xg=gate, xd1=vdd ---
set m_c1  [place_nf1 pfet_01v8 Xcm1     2.0 $p_cy 2 0.5  0 1]
set m_c2  [place_nf1 pfet_01v8 Xcm2     4.6 $p_cy 2 0.5  0 1]
set m_se1 [place_nf1 pfet_01v8 Xse1     7.2 $p_cy 2 0.15 0 1]
set m_pt  [place_nf1 pfet_01v8 Xci_ptop 9.8 $p_cy 4 0.15 0 1]
set m_pm  [place_nf1 pfet_01v8 Xci_pmid 12.4 $p_cy 4 0.15 0 1]
set m_ckp [place_nf1 pfet_01v8 Xinv_clk 15.0 $p_cy 1 0.15 0 1]
set m_l1  [place_nf1 pfet_01v8 Xl1      17.6 $p_cy 4 0.15 0 1]
set m_l3  [place_nf1 pfet_01v8 Xl3      20.2 $p_cy 1 0.5  0 1]
set m_o1  [place_nf1 pfet_01v8 Xo1      22.8 $p_cy 4 0.15 0 1]
set m_ob1 [place_nf1 pfet_01v8 Xob1     25.4 $p_cy 4 0.15 0 1]
# --- N row (topc=1 botc=0): xd0=signal, xg=gate, xd1=tail/vss ---
set m_d1 [place_nf1 nfet_01v8 Xdi1      2.0 $n_cy 2 0.5  1 0]
set m_d2 [place_nf1 nfet_01v8 Xdi2      4.6 $n_cy 2 0.5  1 0]
set m_dt [place_nf1 nfet_01v8 Xdt       7.2 $n_cy 2.4 0.8 1 0]
set m_se2 [place_nf1 nfet_01v8 Xse2     9.8 $n_cy 1 0.15 1 0]
set m_nm [place_nf1 nfet_01v8 Xci_nmid 12.4 $n_cy 2 0.15 1 0]
set m_nb [place_nf1 nfet_01v8 Xci_nbot 15.0 $n_cy 4 0.15 1 0]
set m_ckn [place_nf1 nfet_01v8 Xinv_clkn 17.6 $n_cy 0.5 0.15 1 0]
set m_l2 [place_nf1 nfet_01v8 Xl2      20.2 $n_cy 2 0.15 1 0]
set m_l4 [place_nf1 nfet_01v8 Xl4      22.8 $n_cy 0.5 0.5 1 0]
set m_o2 [place_nf1 nfet_01v8 Xo2      25.4 $n_cy 2 0.15 1 0]
set m_ob2 [place_nf1 nfet_01v8 Xob2    28.0 $n_cy 2 0.15 1 0]

# ---------- supplies: VDD drops (P xd1 up to rail; Xci_pmid has no vdd: mid/mid_a only) ----------
foreach d [list $m_c1 $m_c2 $m_se1 $m_pt $m_ckp $m_l1 $m_l3 $m_o1 $m_ob1] {
    set xd1 [dict get $d xd1]
    set wtop [expr {$p_cy + ([dict get $d yt] - $p_cy) + 0.18}]
    paint_rect metal1 [expr {$xd1 - 0.10}] $wtop [expr {$xd1 + 0.10}] 13.90
}
# ---------- supplies: VSS drops (N xd1=vss down to rail) ----------
foreach d [list $m_dt $m_se2 $m_nb $m_ckn $m_l2 $m_l4 $m_o2 $m_ob2] {
    set xd1 [dict get $d xd1]
    set wbot [expr {$n_cy - ($n_cy - [dict get $d yb]) - 0.155}]
    paint_rect metal1 [expr {$xd1 - 0.10}] 1.00 [expr {$xd1 + 0.10}] $wbot
}

# ---------- tail_s: L1 + L2 links + vias + M2 bus ----------
paint_rect metal1 2.10 3.90 2.67 4.10
paint_rect metal1 4.85 3.90 6.80 4.10
put_via1 2.57 $n_cy
put_via1 5.17 $n_cy
paint_rect metal2 2.41 [expr {$n_cy - 0.16}] 5.33 [expr {$n_cy + 0.16}]
# ---------- mid_b link ----------
paint_rect metal1 12.52 3.90 14.88 4.10

# ---------- N-gate stubs + T66 segments ----------
paint_rect metal1 1.90 5.235 2.10 $y_nt
put_via1 2.0 $y_nt
paint_rect metal2 1.70 [expr {$y_nt - 0.16}] 2.30 [expr {$y_nt + 0.16}]
paint_rect metal1 4.50 5.235 4.75 $y_nt
put_via1 4.65 $y_nt
paint_rect metal2 4.55 [expr {$y_nt - 0.16}] 5.05 [expr {$y_nt + 0.16}]
paint_rect metal1 7.10 5.435 7.30 $y_nt
put_via1 7.2 $y_nt
paint_rect metal2 6.90 [expr {$y_nt - 0.16}] 7.50 [expr {$y_nt + 0.16}]
paint_rect metal1 9.75 4.735 10.00 $y_nt
put_via1 9.88 $y_nt
paint_rect metal2 9.50 [expr {$y_nt - 0.16}] 10.10 [expr {$y_nt + 0.16}]
paint_rect metal1 14.90 6.15 15.10 $y_nt
put_via1 15.0 6.32
paint_rect metal1 17.50 4.485 17.70 $y_nt
put_via1 17.6 $y_nt
paint_rect metal2 14.70 [expr {$y_nt - 0.16}] 17.90 [expr {$y_nt + 0.16}]
paint_rect metal1 20.10 5.235 20.30 $y_nt
put_via1 20.2 $y_nt
paint_rect metal2 19.90 [expr {$y_nt - 0.16}] 20.50 [expr {$y_nt + 0.16}]
paint_rect metal1 22.69 3.90 22.87 6.80
put_via1 22.78 $y_nt
paint_rect metal1 25.37 5.15 25.65 $y_nt
put_via1 25.56 $y_nt
paint_rect metal2 22.50 [expr {$y_nt - 0.16}] 25.70 [expr {$y_nt + 0.16}]
paint_rect metal1 27.90 5.235 28.10 $y_nt
put_via1 28.0 $y_nt
paint_rect metal2 27.70 [expr {$y_nt - 0.16}] 28.30 [expr {$y_nt + 0.16}]

# ---------- di net ----------
paint_rect metal1 1.13 3.90 1.88 4.10
put_via1 1.60 $n_cy
paint_rect metal2 1.00 [expr {$n_cy - 0.16}] 1.88 [expr {$n_cy + 0.16}]
paint_rect metal2 0.84 3.50 1.16 $p_cy
paint_rect metal1 1.13 10.90 1.88 11.10
put_via1 1.60 $p_cy
paint_rect metal2 1.00 [expr {$p_cy - 0.16}] 1.88 [expr {$p_cy + 0.16}]
paint_rect metal1 1.90 $y_pt 2.10 9.745
put_via1 2.0 $y_pt
paint_rect metal1 4.50 $y_pt 4.70 9.745
put_via1 4.6 $y_pt
paint_rect metal2 1.00 [expr {$y_pt - 0.16}] 4.90 [expr {$y_pt + 0.16}]

# ---------- dq net ----------
paint_rect metal1 3.98 4.00 4.18 4.72
put_via1 4.08 4.72
paint_rect metal2 3.79 [expr {4.72 - 0.16}] 4.47 [expr {4.72 + 0.16}]
paint_rect metal2 3.79 4.72 4.11 7.20
paint_rect metal2 3.79 [expr {7.20 - 0.16}] 9.96 [expr {7.20 + 0.16}]
paint_rect metal2 9.64 6.60 9.96 7.20
paint_rect metal2 5.80 7.20 6.12 8.20
paint_rect metal1 3.73 10.90 4.48 11.10
put_via1 4.20 $p_cy
paint_rect metal2 3.60 [expr {$p_cy - 0.16}] 5.76 [expr {$p_cy + 0.16}]
paint_rect metal2 5.44 8.20 5.76 $p_cy
paint_rect metal1 7.15 $y_pt 7.40 9.86
put_via1 7.27 8.20
paint_rect metal2 5.41 [expr {8.20 - 0.16}] 7.45 [expr {8.20 + 0.16}]

# ---------- sout net (all on B1@7.7; N-ext/P-stub merge in M1, no 9.4 track) ----------
paint_rect metal1 6.70 7.55 6.90 $p_cy
put_via1 6.79 7.70
paint_rect metal1 9.20 $n_cy 9.50 7.70
put_via1 9.32 7.70
paint_rect metal2 6.61 [expr {7.70 - 0.16}] 12.63 [expr {7.70 + 0.16}]
paint_rect metal1 12.42 5.00 12.62 8.10
paint_rect metal1 12.28 $y_pt 12.52 8.745
put_via1 12.44 7.70

# ---------- mid net ----------
paint_rect metal1 11.90 $n_cy 12.10 $p_cy
put_via1 12.00 7.20
paint_rect metal1 19.60 10.90 20.00 11.10
put_via1 19.80 $p_cy
paint_rect metal2 18.50 [expr {$p_cy - 0.16}] 24.41 [expr {$p_cy + 0.16}]
paint_rect metal2 24.00 7.00 24.32 11.00
paint_rect metal1 22.20 $n_cy 22.43 7.20
put_via1 22.31 7.20
paint_rect metal2 11.87 [expr {7.20 - 0.16}] 24.36 [expr {7.20 + 0.16}]
paint_rect metal2 20.04 6.60 20.36 7.20
paint_rect metal2 17.44 7.20 17.76 8.60
paint_rect metal1 17.58 8.20 17.88 8.745
put_via1 17.73 8.40
paint_rect metal2 14.55 [expr {8.52 - 0.16}] 17.60 [expr {8.52 + 0.16}]

# ---------- latch net (upper P-gates @8.4 joined to lower N-gates @6.6/@4.0 via M1/M2; M1 crosses q-H, M2 avoids it) ----------
paint_rect metal1 17.00 8.30 17.31 $p_cy
put_via1 17.10 9.10
paint_rect metal2 17.02 8.86 18.70 9.20
paint_rect metal2 18.68 8.40 19.26 9.00
paint_rect metal1 19.73 $n_cy 19.93 4.10
put_via1 19.83 $n_cy
paint_rect metal2 19.37 [expr {$n_cy - 0.16}] 23.00 [expr {$n_cy + 0.16}]
paint_rect metal2 22.74 4.00 23.06 4.66
put_via1 22.90 4.50
paint_rect metal1 22.85 6.60 23.05 8.55
put_via1 22.95 6.60
put_via1 22.95 8.40
paint_rect metal1 20.10 8.40 20.30 10.245
put_via1 20.2 8.40
paint_rect metal1 22.74 8.40 23.10 8.745
put_via1 22.95 8.40
paint_rect metal2 19.10 [expr {8.40 - 0.16}] 23.10 [expr {8.40 + 0.16}]

# ---------- q net (P-drain M1 to M2-H@12.5 over mid-V/mid-P to N-drain M1 to H@6.1; y-gaps clear DRC; P-gate via jog avoids latch-H) ----------
paint_rect metal1 21.75 7.70 22.51 11.00
paint_rect metal1 21.75 6.10 21.89 7.80
put_via1 21.78 6.20
paint_rect metal2 21.60 6.06 22.50 6.26
paint_rect metal1 24.94 $n_cy 25.10 7.70
put_via1 25.02 6.10
paint_rect metal2 22.40 [expr {6.10 - 0.16}] 28.16 [expr {6.10 + 0.16}]
paint_rect metal1 25.30 8.40 25.50 8.86
put_via1 25.40 8.65
paint_rect metal2 25.24 8.49 26.18 8.81
paint_rect metal2 25.86 6.10 26.18 8.65
paint_rect metal2 27.84 6.10 28.16 6.60

# ---------- qn net ----------
paint_rect metal1 24.63 10.90 25.28 11.10
put_via1 24.73 $p_cy
paint_rect metal1 27.23 3.90 27.88 4.10
put_via1 27.33 $n_cy
paint_rect metal2 24.57 [expr {$p_cy - 0.16}] 29.66 [expr {$p_cy + 0.16}]
paint_rect metal2 27.00 [expr {7.40 - 0.16}] 29.50 [expr {7.40 + 0.16}]
paint_rect metal2 27.17 3.84 29.00 4.16
paint_rect metal2 28.46 4.00 28.78 7.40
paint_rect metal2 28.84 7.40 29.16 $p_cy

# ---------- clk net (gate-x spine x=15.0 serves N-k5 + P-k5; M1 spine only, no M2 island to avoid clkn_B short) ----------
paint_rect metal1 14.90 6.15 15.10 10.30
# (deleted M2 island @8.0 + via: dead stub shorted clkn_B)

# ---------- clk_n net (T-island @8.40 clears sout B1@7.7 by 0.38) ----------
paint_rect metal1 9.80 $y_pt 10.10 8.745
put_via1 9.97 8.40
paint_rect metal2 9.72 8.24 10.25 8.56
paint_rect metal1 14.13 10.90 14.88 11.10
put_via1 14.23 $p_cy
paint_rect metal2 13.95 [expr {$y_pt - 0.16}] 14.35 [expr {$y_pt + 0.16}]
paint_rect metal2 14.07 $y_pt 14.39 $p_cy
paint_rect metal2 9.64 8.74 14.39 9.06
paint_rect metal2 9.64 8.06 9.96 8.90
paint_rect metal1 16.79 3.90 17.30 4.34
put_via1 16.93 $n_cy
paint_rect metal1 16.96 4.30 17.16 7.70
put_via1 17.06 7.70
paint_rect metal2 13.05 [expr {7.70 - 0.16}] 17.20 [expr {7.70 + 0.16}]
paint_rect metal2 12.89 7.70 13.21 8.90

# ---------- mid_a net (M2 bridge @11.9 + risers + diffusion jog-vias) ----------
paint_rect metal1 8.93 10.90 9.68 11.10
put_via1 9.03 $p_cy
paint_rect metal1 12.52 10.90 13.17 11.10
put_via1 13.07 $p_cy
paint_rect metal2 8.87 $p_cy 9.19 11.90
paint_rect metal2 12.91 $p_cy 13.23 11.90
paint_rect metal2 8.87 [expr {11.90 - 0.16}] 13.23 [expr {11.90 + 0.16}]

# ---------- ports ----------
put_port ip metal2 1.70 6.44 2.30 6.76 1
put_port in metal2 4.50 6.44 5.00 6.76 2
put_port clk metal2 14.70 6.44 17.90 6.76 3
put_port vbias metal2 6.90 6.44 7.50 6.76 4
put_port q metal2 25.10 5.94 25.70 6.26 5
put_port qn metal2 27.00 7.24 28.00 7.56 6
put_port vdd metal1 0.00 13.90 0.80 14.70 7
put_port vss metal1 0.00 0.20 0.80 1.00 8

save phase_sense_dff.mag
drc style drc(full)
drc check
drc catchup
puts "=== phase_sense_dff DRC ==="
drc count total
select top cell
set ::dbf [open "drc_boxes.log" w]
foreach {why boxes} [drc listall why] {
    puts "  DFF_DRC ([llength $boxes]): $why | sample=[lindex $boxes 0]"
    puts $::dbf "RULE: $why N=[llength $boxes]"
    foreach b $boxes { puts $::dbf "  $b" }
}
close $::dbf

extract all
ext2spice lvs
ext2spice hierarchy off
ext2spice subcircuit top on
ext2spice -o phase_sense_dff_lvs.spice
ext2spice hierarchy on
ext2spice cthresh 0
ext2spice rthresh 0
ext2spice -o phase_sense_dff_pex.spice

gds write phase_sense_dff.gds
