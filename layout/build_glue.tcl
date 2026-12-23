# build_glue.tcl — Builds clk_inv_cell, shil_and3_cell, miso_mux_cell (12um standard height)
crashbackups stop

proc paint_rect {layer x1 y1 x2 y2} {
    set xa [expr {min($x1,$x2)}]; set xb [expr {max($x1,$x2)}]
    set ya [expr {min($y1,$y2)}]; set yb [expr {max($y1,$y2)}]
    box values ${xa}um ${ya}um ${xb}um ${yb}um
    paint $layer
}
proc put_via1 {cx cy} {
    box values [expr {$cx-0.13}]um [expr {$cy-0.13}]um [expr {$cx+0.13}]um [expr {$cy+0.13}]um
    sky130::via1_draw
}
proc put_via2 {cx cy} {
    box values [expr {$cx-0.14}]um [expr {$cy-0.14}]um [expr {$cx+0.14}]um [expr {$cy+0.14}]um
    sky130::via2_draw
}
proc put_port {name layer x1 y1 x2 y2 idx} {
    paint_rect $layer $x1 $y1 $x2 $y2
    box values ${x1}um ${y1}um ${x2}um ${y2}um
    label $name c $layer
    port make $idx
}
proc place_fet {devtype instname cx cy w l} {
    box values 0um 0um 0um 0um
    magic::gencell sky130::sky130_fd_pr__${devtype} $instname \
        w $w l $l nf 1 m 1 guard 0 topc 0 botc 1 conn_gates 0 \
        full_metal 1 viasrc 100 viadrn 100 viagate 100 doports 0
    select cell $instname
    set bb [box values]
    set x1 [magic::i2u [lindex $bb 0]]; set y1 [magic::i2u [lindex $bb 1]]
    set x2 [magic::i2u [lindex $bb 2]]; set y2 [magic::i2u [lindex $bb 3]]
    set cur_cx [expr {($x1+$x2)/2.0}]
    set is_pfet [string match "pfet*" $devtype]
    set pad [expr {$is_pfet ? 0.49 : 0.285}]
    set cur_cy [expr {$y2 - ($w/2.0 + $pad)}]
    move e [expr {$cx-$cur_cx}]um
    move n [expr {$cy-$cur_cy}]um
    select clear
}
proc draw_shell {W} {
    # Power rails & well/substrate taps matching spi_bit_cell_v2 (12um height)
    paint_rect nwell -0.3 5.50 [expr {$W+0.3}] 12.00
    paint_rect metal1 0.0 10.90 $W 11.70
    paint_rect metal1 0.0 0.20 $W 1.00
    paint_rect nsd 0.5 11.05 [expr {$W-0.5}] 11.55
    paint_rect li  0.5 11.10 [expr {$W-0.5}] 11.50
    paint_rect psd 0.5 0.35 [expr {$W-0.5}] 0.85
    paint_rect li  0.5 0.40 [expr {$W-0.5}] 0.80
    for {set tx 1.0} {$tx <= [expr {$W-0.99}]} {set tx [expr {$tx+1.0}]} {
        paint_rect nsc [expr {$tx-0.085}] 11.215 [expr {$tx+0.085}] 11.385
        box values [expr {$tx-0.085}]um 11.215um [expr {$tx+0.085}]um 11.385um
        sky130::mcon_draw horz
        paint_rect psc [expr {$tx-0.085}] 0.515 [expr {$tx+0.085}] 0.685
        box values [expr {$tx-0.085}]um 0.515um [expr {$tx+0.085}]um 0.685um
        sky130::mcon_draw horz
    }
}
# For l=0.5, wN=1.0, wP=2.0: S/D X = cx +/- 0.645, N gate y = 2.075, P gate y = 7.60
proc gate_tie {cx} {
    paint_rect metal1 [expr {$cx-0.09}] 2.075 [expr {$cx+0.09}] 7.60
}
proc m2_pad_via1 {cx cy} {
    paint_rect metal2 [expr {$cx-0.20}] [expr {$cy-0.20}] [expr {$cx+0.20}] [expr {$cy+0.20}]
    put_via1 $cx $cy
}
proc m2_pad_via12 {cx cy} {
    paint_rect metal2 [expr {$cx-0.20}] [expr {$cy-0.20}] [expr {$cx+0.20}] [expr {$cy+0.20}]
    put_via1 $cx $cy
    put_via2 $cx $cy
}
proc m2_h {y x1 x2} {
    paint_rect metal2 [expr {min($x1,$x2)}] [expr {$y-0.14}] [expr {max($x1,$x2)}] [expr {$y+0.14}]
}
proc m3_v {x y1 y2} {
    paint_rect metal3 [expr {$x-0.20}] [expr {min($y1,$y2)}] [expr {$x+0.20}] [expr {max($y1,$y2)}]
}
proc m3_h {y x1 x2} {
    paint_rect metal3 [expr {min($x1,$x2)}] [expr {$y-0.20}] [expr {max($x1,$x2)}] [expr {$y+0.20}]
}
proc finish_cell {name} {
    save ${name}.mag
    gds write ${name}.gds
    select top cell
    expand
    drc style drc(full)
    drc euclidean on
    drc on
    drc catchup
    puts "DRC_${name}: [drc list count total]"
    if {[drc list count total] > 0} {
        foreach {why boxes} [drc listall why] {
            puts "  ${name} DRC ([llength $boxes]): $why | [lindex $boxes 0]"
        }
    }
    extract do local
    extract no all
    extract all
    antennacheck
    ext2spice lvs
    ext2spice -o ${name}_lvs.spice
}

# ==========================================================
# 1. clk_inv_cell (W=8.0, 2 FETs at cx=4.0)
# ==========================================================
cellname create clk_inv_cell
load clk_inv_cell
draw_shell 8.0
place_fet nfet_01v8 Xn 4.0 3.2 1.0 1.0
place_fet pfet_01v8 Xp 4.0 8.7 2.0 1.0
gate_tie 4.0
# Source ties: N left (3.355) -> VSS, P left (3.355) -> VDD
paint_rect metal1 [expr {3.255-0.09}] 0.60 [expr {3.255+0.09}] 3.20
paint_rect metal1 [expr {3.255-0.09}] 8.70 [expr {3.255+0.09}] 11.30
# Drain tie: right (4.645) N -> P via M1
paint_rect metal1 [expr {4.745-0.09}] 3.20 [expr {4.745+0.09}] 8.70
# Ports on M2
m2_pad_via1 4.0 2.075
m2_h 2.075 0.0 4.0
put_port in metal2 0.0 1.935 0.8 2.215 1
m2_pad_via1 4.645 5.95
m2_h 5.95 4.645 8.0
put_port out metal2 7.2 5.81 8.0 6.09 2
put_port vdd metal1 0.0 10.90 0.8 11.70 3
put_port vss metal1 0.0 0.20 0.8 1.00 4
finish_cell clk_inv_cell

# ==========================================================
# 2. shil_and3_cell (W=18.0, 4 FET columns at cx = 3, 7, 11, 15)
# col0=a, col1=b, col2=c (NAND3), col3=INV (nb->out)
# ==========================================================
cellname create shil_and3_cell
load shil_and3_cell
draw_shell 18.0
set XS {3.0 7.0 11.0 15.0}
for {set i 0} {$i < 4} {incr i} {
    set cx [lindex $XS $i]
    place_fet nfet_01v8 Xn$i $cx 3.2 1.0 1.0
    place_fet pfet_01v8 Xp$i $cx 8.7 2.0 1.0
    gate_tie $cx
}
# PFETs 0,1,2,3: left (cx-0.645) -> VDD
foreach cx $XS {
    set xl [expr {$cx-0.745}]
    paint_rect metal1 [expr {$xl-0.09}] 8.70 [expr {$xl+0.09}] 11.30
}
# NFETs series chain: N0.L(2.355)=nb, N0.R(3.645)--N1.L(6.355)=n1, N1.R(7.645)--N2.L(10.355)=n2, N2.R(11.645)->VSS
paint_rect metal1 [expr {3.645-0.09}] 3.10 [expr {6.355+0.09}] 3.30
paint_rect metal1 [expr {7.645-0.09}] 3.10 [expr {10.355+0.09}] 3.30
paint_rect metal1 [expr {11.745-0.09}] 0.60 [expr {11.745+0.09}] 3.20
# INV N3: L(14.355)->VSS, R(15.645)->P3.R(15.645)=out
paint_rect metal1 [expr {14.255-0.09}] 0.60 [expr {14.255+0.09}] 3.20
paint_rect metal1 [expr {15.745-0.09}] 3.20 [expr {15.745+0.09}] 8.70
# Net nb: N0.L(2.355,3.2) + P0.R(3.645,8.7) + P1.R(7.645,8.7) + P2.R(11.645,8.7) + G3(15.0,6.5) via M2 trunk y=5.50
m2_pad_via1 2.355 3.20
paint_rect metal2 [expr {2.355-0.14}] 3.20 [expr {2.355+0.14}] 5.64
foreach cx {3.0 7.0 11.0} {
    set xr [expr {$cx+0.645}]
    m2_pad_via1 $xr 8.70
    paint_rect metal2 [expr {$xr-0.14}] 5.36 [expr {$xr+0.14}] 8.70
}
m2_pad_via1 15.0 5.50
m2_h 5.50 2.215 15.14
# Inputs a,b,c: bring out on M2 to west edge at y=2.075 (a), 4.30 (b), 6.50 (c) -> via M3? Even simpler: south M3 ports!
# Put a, b, c as M2 pads on gate ties + M3 vertical ports to south edge (y=0.0..1.2)!
foreach {nm cx idx} {a 3.0 1 b 7.0 2 c 11.0 3} {
    m2_pad_via12 $cx 2.075
    m3_v $cx 0.0 2.275
    put_port $nm metal3 [expr {$cx-0.20}] 0.0 [expr {$cx+0.20}] 1.0 $idx
}
# Output out on M2 east edge
m2_pad_via1 15.645 5.95
m2_h 5.95 15.645 18.0
put_port out metal2 17.2 5.81 18.0 6.09 4
put_port vdd metal1 0.0 10.90 0.8 11.70 5
put_port vss metal1 0.0 0.20 0.8 1.00 6
finish_cell shil_and3_cell

# ==========================================================
# 3. miso_mux_cell (W=30.0, 7 FET columns at cx = 3,7,11,15,19,23,27)
# col0=INV(sel->selb)
# col1(selb), col2(a) -> NAND2_A (na)
# col3(sel),  col4(b) -> NAND2_B (nb)
# col5(na),   col6(nb)-> NAND2_O (out)
# ==========================================================
cellname create miso_mux_cell
load miso_mux_cell
draw_shell 30.0
set MX {3.0 7.0 11.0 15.0 19.0 23.0 27.0}
for {set i 0} {$i < 7} {incr i} {
    set cx [lindex $MX $i]
    place_fet nfet_01v8 Xn$i $cx 3.2 1.0 1.0
    place_fet pfet_01v8 Xp$i $cx 8.7 2.0 1.0
    gate_tie $cx
}
# All PFETs left (cx-0.645) -> VDD
foreach cx $MX {
    set xl [expr {$cx-0.745}]
    paint_rect metal1 [expr {$xl-0.09}] 8.70 [expr {$xl+0.09}] 11.30
}
# INV col0 (cx=3): N0.L(2.355)->VSS; N0.R(3.645)--P0.R(3.645)=selb
paint_rect metal1 [expr {2.255-0.09}] 0.60 [expr {2.255+0.09}] 3.20
paint_rect metal1 [expr {3.745-0.09}] 3.20 [expr {3.745+0.09}] 8.70
# NAND2_A col1(7),col2(11): N1.L(6.355)=na, N1.R(7.645)--N2.L(10.355)=na_m, N2.R(11.645)->VSS
paint_rect metal1 [expr {7.645-0.09}] 3.10 [expr {10.355+0.09}] 3.30
paint_rect metal1 [expr {11.745-0.09}] 0.60 [expr {11.745+0.09}] 3.20
# NAND2_B col3(15),col4(19): N3.L(14.355)=nb, N3.R(15.645)--N4.L(18.355)=nb_m, N4.R(19.645)->VSS
paint_rect metal1 [expr {15.645-0.09}] 3.10 [expr {18.355+0.09}] 3.30
paint_rect metal1 [expr {19.745-0.09}] 0.60 [expr {19.745+0.09}] 3.20
# NAND2_O col5(23),col6(27): N5.L(22.355)=out, N5.R(23.645)--N6.L(26.355)=no_m, N6.R(27.645)->VSS
paint_rect metal1 [expr {23.645-0.09}] 3.10 [expr {26.355+0.09}] 3.30
paint_rect metal1 [expr {27.745-0.09}] 0.60 [expr {27.745+0.09}] 3.20

# Internal wiring on distinct M2/M3 tracks:
# sel: G0(3.0,2.075) -- G3(15.0,2.075) via M2 y=2.075? No, crosses G1,G2! Use M3 y=1.60!
m2_pad_via12 3.0 2.075
m2_pad_via12 15.0 2.075
m3_v 3.0 0.0 2.275
m3_v 15.0 1.40 2.275
m3_h 1.60 2.80 15.20
put_port sel metal3 2.80 0.0 3.20 1.0 1

# selb: col0 drain (3.645,5.00) -> G1 (7.0,5.00) on M2 y=5.00
m2_pad_via1 3.645 5.00
m2_pad_via1 7.0 5.00
m2_h 5.00 3.645 7.00

# na: N1.L(6.355,3.2) + P1.R(7.645,8.7) + P2.R(11.645,8.7) + G5(23.0,6.2) -> use M3 at y=6.20!
m2_pad_via12 6.355 3.20
m3_v 6.355 3.00 6.40
m2_pad_via12 7.645 8.70
m3_v 7.645 6.00 8.90
m2_pad_via12 11.645 8.70
m3_v 11.645 6.00 8.90
m2_pad_via12 23.0 6.20
m3_h 6.20 6.405 23.20

# nb: N3.L(14.355,3.2) + P3.R(15.645,8.7) + P4.R(19.645,8.7) + G6(27.0,4.5) -> use M2 at y=4.50 (clear of selb at 3.4..7.0 and out at 22.6..30.0!)
m2_pad_via1 14.355 3.20
paint_rect metal2 [expr {14.355-0.14}] 3.20 [expr {14.355+0.14}] 4.64
m2_pad_via1 15.645 8.70
paint_rect metal2 [expr {15.645-0.14}] 4.36 [expr {15.645+0.14}] 8.70
m2_pad_via1 19.645 8.70
paint_rect metal2 [expr {19.645-0.14}] 4.36 [expr {19.645+0.14}] 8.70
m2_h 4.50 14.215 19.80
put_via2 19.645 4.50
m2_pad_via12 27.0 4.50
m3_h 4.50 19.445 27.20

# out: N5.L(22.355,3.2) + P5.R(23.645,8.7) + P6.R(27.645,8.7) -> M2 y=7.60 to east edge (30.0)
m2_pad_via1 22.355 3.20
paint_rect metal2 [expr {22.355-0.14}] 3.20 [expr {22.355+0.14}] 7.74
m2_pad_via1 23.645 8.70
paint_rect metal2 [expr {23.645-0.14}] 7.46 [expr {23.645+0.14}] 8.70
m2_pad_via1 27.645 8.70
paint_rect metal2 [expr {27.645-0.14}] 7.46 [expr {27.645+0.14}] 8.70
m2_h 7.60 22.215 30.0
put_port out metal2 29.2 7.46 30.0 7.74 4

# Input ports a (G2=11.0) and b (G4=19.0) on M3 south edge (clear of sel M3 h at y=1.60 -> put a,b on north M3 or south M2? Put on M2 south! M2 y=0..2.075 is clear!)
m2_pad_via1 11.0 2.075
paint_rect metal2 [expr {11.0-0.14}] 0.0 [expr {11.0+0.14}] 2.075
put_port a metal2 10.86 0.0 11.14 0.8 2
m2_pad_via1 19.0 2.075
paint_rect metal2 [expr {19.0-0.14}] 0.0 [expr {19.0+0.14}] 2.075
put_port b metal2 18.86 0.0 19.14 0.8 3

put_port vdd metal1 0.0 10.90 0.8 11.70 5
put_port vss metal1 0.0 0.20 0.8 1.00 6
finish_cell miso_mux_cell

quit -noprompt
