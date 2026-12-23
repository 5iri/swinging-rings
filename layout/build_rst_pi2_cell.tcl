# ============================================================================
# rst_pi2_cell: quadrature reset transmission gates (4 FETs, 10.0 x 10.0 um)
# From spice/cells.spice diff_ring_osc4 reset switches:
#   Xrst_np ip rst  ref_qp vss nfet w=2.0 l=0.25
#   Xrst_pp ip rstb ref_qp vdd pfet w=4.0 l=0.25
#   Xrst_nn in rst  ref_qn vss nfet w=2.0 l=0.25
#   Xrst_pn in rstb ref_qn vdd pfet w=4.0 l=0.25
# Layout notes (all dimensions verified against gencell CIF geometry):
#  - NFET (w=2.0/0.25): gate pad m1 0.29x0.23 at (xg, cyg-1.275);
#    diff m1 pads 0.23 wide at (xd, ...) spanning cyg-1.0..cyg+1.0.
#  - PFET (w=4.0/0.25): gate pad m1 at (xg, cyg-2.32);
#    diff m1 pads spanning cyg-2.02..cyg+2.02.
#  - N row cy=2.8, P row cy=7.0 -> device bboxes disjoint (gap 0.66).
#  - nwell 4.40..10.0 clears N-active by 0.47, encloses P-implant by 0.47.
#  - N-side m1 jogs are x-clipped to avoid neighbor-diff pads.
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
    return 1
}

cellname create rst_pi2_cell
load rst_pi2_cell

# --- N-well for PFET pair ---
paint_rect nwell 0.00 4.40 10.00 10.00

# --- Top VDD rail (metal1) + N-well tap bar (clears P-poly top at ~9.13) ---
paint_rect metal1 0.00 9.30 10.00 9.95
paint_rect nsd    0.50 9.42 9.50 9.80
paint_rect li     0.60 9.46 9.40 9.79
for {set tx 1.0} {$tx <= 9.01} {set tx [expr {$tx + 1.0}]} {
    paint_rect nsc  [expr {$tx - 0.085}] 9.54 [expr {$tx + 0.085}] 9.71
    box values [expr {$tx - 0.085}]um 9.54um [expr {$tx + 0.085}]um 9.71um
    sky130::mcon_draw horz
}

# --- Bottom VSS rail (metal1) + P-sub tap bar ---
paint_rect metal1 0.00 0.20 10.00 1.00
paint_rect psd    0.50 0.35 9.50 0.85
paint_rect li     0.60 0.40 9.40 0.80
for {set tx 1.0} {$tx <= 9.01} {set tx [expr {$tx + 1.0}]} {
    paint_rect psc  [expr {$tx - 0.085}] 0.515 [expr {$tx + 0.085}] 0.685
    box values [expr {$tx - 0.085}]um 0.515um [expr {$tx + 0.085}]um 0.685um
    sky130::mcon_draw horz
}

# --- Devices (nf=1 isolated fingers; N cy=2.8, P cy=7.0) ---
place_abutted_strip nfet_01v8 Xn1_strip 2.50 2.80 2.0 0.25 1 0 1
place_abutted_strip nfet_01v8 Xn2_strip 7.50 2.80 2.0 0.25 1 0 1
place_abutted_strip pfet_01v8 Xp1_strip 2.50 7.00 4.0 0.25 1 0 1
place_abutted_strip pfet_01v8 Xp2_strip 7.50 7.00 4.0 0.25 1 0 1

# --- NFET gate m1 stubs (top 1.63 clears diff pads at 1.80 by 0.17) ---
foreach x {2.50 7.50} {
    paint_rect metal1 [expr {$x - 0.18}] 1.35 [expr {$x + 0.18}] 1.63
}
# --- PFET gate m1 stubs (top 4.82 clears diff pads at 4.98 by 0.16) ---
foreach x {2.50 7.50} {
    paint_rect metal1 [expr {$x - 0.18}] 4.52 [expr {$x + 0.18}] 4.82
}

# --- NFET diff m1 jogs (x-clipped; overlap own pad, clear neighbor pad) ---
# ip: d0=2.23 -> via (2.00,2.55)
paint_rect metal1 1.84 2.14 2.42 2.71
# ref_qp: d1=2.77 -> via (3.70,2.30)
paint_rect metal1 2.64 2.14 3.86 2.46
# in: d0=7.23 -> via (6.90,2.30)
paint_rect metal1 6.74 2.14 7.36 2.46
# ref_qn: d1=7.77 -> via (8.30,2.30)
paint_rect metal1 7.64 2.14 8.46 2.46

# --- PFET diff m1 stubs (cover via1 boxes at y=6.20; P1: 2.23/2.77, P2: 7.23/7.77) ---
foreach x {2.23 2.77 7.23 7.77} {
    paint_rect metal1 [expr {$x - 0.15}] 5.90 [expr {$x + 0.15}] 6.50
}

# --- metal2: rst bus (y=1.33..1.65) to NFET gates ---
paint_rect metal2 0.00 1.33 7.66 1.65
put_via1 2.50 1.49
put_via1 7.50 1.49

# --- metal2: signal verticals at island-cleared x ---
# ip @2.00 (P1 gate island starts 2.34: gap 0.18)
put_via1 2.00 2.55
paint_rect metal2 1.84 2.39 2.16 6.36
paint_rect metal2 0.00 6.04 2.42 6.36
# ref_qp @3.70
put_via1 3.70 2.30
paint_rect metal2 3.54 1.84 3.86 6.36
paint_rect metal2 0.00 1.84 3.86 2.16
paint_rect metal2 3.11 5.44 4.43 5.76
# in @6.90, exits at top edge
put_via1 6.90 2.30
paint_rect metal2 6.74 2.30 7.12 9.95
paint_rect metal2 6.74 6.04 7.39 6.36
# ref_qn @8.30
put_via1 8.30 2.30
paint_rect metal2 8.14 2.30 8.46 7.06
paint_rect metal2 7.99 6.74 10.00 7.06
paint_rect metal2 7.61 6.04 8.46 6.36
# ref_qp island at P-diff row tying vertical to P1-d1 via
paint_rect metal2 2.58 6.04 3.86 6.36

# --- metal2 islands tying verticals to PFET diffs ---
put_via1 2.23 6.20
put_via1 2.77 6.20
put_via1 7.23 6.20
put_via1 7.77 6.20
# (islands already painted above: ip/ref_qp/in spans cover these vias)

# --- metal2 PFET-gate islands + metal3 rstb bus ---
paint_rect metal2 2.34 4.50 2.66 4.82
paint_rect metal2 7.34 4.50 7.66 4.82
put_via1 2.50 4.66
put_via1 7.50 4.66
paint_rect metal3 0.00 4.50 10.00 4.84
put_via2 2.50 4.66
put_via2 7.50 4.66

# --- Ports ---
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
writeall force
quit -noprompt
