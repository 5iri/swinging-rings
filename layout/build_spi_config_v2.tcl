# build_spi_config_v2.tcl — 8 rows x 14 bits (560x96) + active buffer strip + 112 cfg M4 escapes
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
proc put_via3 {cx cy} {
    box values [expr {$cx-0.16}]um [expr {$cy-0.16}]um [expr {$cx+0.16}]um [expr {$cy+0.16}]um
    sky130::via3_draw
}
proc put_port {name layer x1 y1 x2 y2 idx} {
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
proc m2trunk {y x1 x2} { paint_rect metal2 $x1 [expr {$y-0.14}] $x2 [expr {$y+0.14}] }
proc m3vert {x y1 y2} { paint_rect metal3 [expr {$x-0.20}] $y1 [expr {$x+0.20}] $y2 }
proc m4vert {x y1 y2} { paint_rect metal4 [expr {$x-0.20}] $y1 [expr {$x+0.20}] $y2 }
proc m4horiz {y x1 x2} { paint_rect metal4 $x1 [expr {$y-0.20}] $x2 [expr {$y+0.20}] }

load spi_bit_cell_v2
cellname create spi_config_112b_v2
load spi_config_112b_v2

set CW 40.0; set CH 12.0; set NX 14; set NY 8
set AW [expr {$CW*$NX}]; set AH [expr {$CH*$NY}]

# --- array instances ---
for {set r 0} {$r < $NY} {incr r} {
    for {set c 0} {$c < $NX} {incr c} {
        set ix [expr {$c*$CW}]; set iy [expr {$r*$CH + 0.2}]
        box values ${ix}um ${iy}um [expr {$ix+$CW}]um [expr {$iy+$CH}]um
        getcell spi_bit_cell_v2
    }
}
# --- intra-row seam stitch (q->d), exact cell coordinates (y=6.70) ---
for {set r 0} {$r < $NY} {incr r} {
    set yq [expr {$r*$CH + 6.70}]
    for {set c 0} {$c < [expr {$NX-1}]} {incr c} {
        set xe [expr {($c+1)*$CW}]
        paint_rect metal2 [expr {$xe-0.8}] [expr {$yq-0.14}] [expr {$xe+0.8}] [expr {$yq+0.14}]
    }
}
# --- inter-row hops east->west (7 hops), yj in inter-row M1 gap (12.15) to clear M2 trunks ---
for {set r 0} {$r < [expr {$NY-1}]} {incr r} {
    set yq [expr {$r*$CH + 6.70}]
    set yd [expr {($r+1)*$CH + 6.70}]
    set yj [expr {$r*$CH + 12.15}]
    paint_rect metal2 [expr {$AW-0.8}] [expr {$yq-0.14}] [expr {$AW+0.7}] [expr {$yq+0.14}]
    put_via2 [expr {$AW+0.5}] $yq
    paint_rect metal3 [expr {$AW+0.3}] $yq [expr {$AW+0.7}] $yj
    put_via2 [expr {$AW+0.5}] $yj
    paint_rect metal2 -0.5 [expr {$yj-0.14}] [expr {$AW+0.5}] [expr {$yj+0.14}]
    paint_rect metal3 -0.5 $yj -0.1 $yd
    paint_rect metal2 -0.5 [expr {$yd-0.14}] 0.8 [expr {$yd+0.14}]
    put_via2 -0.3 $yd
    put_via2 -0.3 $yj
}
# --- west M3 power spines in gap (-6.5 VDD, -5.5 VSS) + direct stacked via1/via2 to M1 rails ---
paint_rect metal3 -6.70 -4.0 -6.30 [expr {$AH+2.0}]
paint_rect metal3 -5.70 -4.0 -5.30 [expr {$AH+2.0}]
for {set r 0} {$r < $NY} {incr r} {
    set yvdd [expr {$r*$CH + 11.30}]; set yvss [expr {$r*$CH + 0.60}]
    paint_rect metal2 -6.70 [expr {$yvdd-0.20}] -6.30 [expr {$yvdd+0.20}]
    put_via1 -6.50 $yvdd
    put_via2 -6.50 $yvdd
    paint_rect metal2 -5.70 [expr {$yvss-0.20}] -5.30 [expr {$yvss+0.20}]
    put_via1 -5.50 $yvss
    put_via2 -5.50 $yvss
}
# --- power M1 extensions west to -28 + taps (nsd inset inside strip nwell by >=0.8um) ---
for {set r 0} {$r < $NY} {incr r} {
    set yvdd [expr {$r*$CH + 11.30}]; set yvss [expr {$r*$CH + 0.60}]
    paint_rect metal1 -28.0 [expr {$yvdd-0.40}] $AW [expr {$yvdd+0.40}]
    paint_rect metal1 -28.0 [expr {$yvss-0.40}] $AW [expr {$yvss+0.40}]
    if {$r % 2 == 0} {
        paint_rect nsd -27.5 [expr {$r*$CH+11.05}] -6.5 [expr {$r*$CH+11.55}]
        paint_rect li -27.5 [expr {$r*$CH+11.10}] -6.5 [expr {$r*$CH+11.50}]
    }
    paint_rect psd -28.0 [expr {$r*$CH+0.35}] -0.2 [expr {$r*$CH+0.85}]
    paint_rect li -28.0 [expr {$r*$CH+0.40}] -0.2 [expr {$r*$CH+0.80}]
}
# strip taps: N-taps inside strip nwell (y=base+11.30), P-taps in substrate (y=base+0.60, base+12.60)
for {set g 0} {$g < 4} {incr g} {
    set base [expr {$g*24}]
    for {set tx -25.0} {$tx <= -7.01} {set tx [expr {$tx+1.0}]} {
        paint_rect nsc [expr {$tx-0.085}] [expr {$base+11.215}] [expr {$tx+0.085}] [expr {$base+11.385}]
        box values [expr {$tx-0.085}]um [expr {$base+11.215}]um [expr {$tx+0.085}]um [expr {$base+11.385}]um
        sky130::mcon_draw horz
    }
    foreach yoff {0.60 12.60} {
        set yy [expr {$base+$yoff}]
        if {$yy < -0.5 || $yy > 96.5} continue
        for {set tx -25.0} {$tx <= -7.01} {set tx [expr {$tx+1.0}]} {
            paint_rect psc [expr {$tx-0.085}] [expr {$yy-0.085}] [expr {$tx+0.085}] [expr {$yy+0.085}]
            box values [expr {$tx-0.085}]um [expr {$yy-0.085}]um [expr {$tx+0.085}]um [expr {$yy+0.085}]um
            sky130::mcon_draw horz
        }
    }
}

# --- buffer strip: nwell islands per group (extend west/east >=0.8um past nsd) ---
for {set g 0} {$g < 4} {incr g} {
    set base [expr {$g*24}]
    paint_rect nwell -28.3 [expr {$base+5.50}] -5.7 [expr {$base+12.0}]
}
set cyN_off 3.2; set cyP_off 8.7
set stripX {-26.0 -23.0 -20.0 -17.0 -14.0 -11.0 -8.0}
# W5C fix: upsize strip inverters N1/P2 -> N3/P3 l=1.0 (same x-offsets, proven
# safe heights) for ~2-3x drive on fixed 28-bit fanout; group-to-group skew is
# killed by construction via full-height common M3 verticals below (single
# sclk_buf/sclkb/cs_buf/rst_buf + mid nets across all 4 groups).
set stripNW {3.0 3.0 3.0 3.0 3.0 3.0 3.0}
set stripPW {3.0 3.0 3.0 3.0 3.0 3.0 3.0}
for {set g 0} {$g < 4} {incr g} {
    set base [expr {$g*24}]
    set cyN [expr {$base+$cyN_off}]; set cyP [expr {$base+$cyP_off}]
    for {set i 0} {$i < 7} {incr i} {
        set cx [lindex $stripX $i]; set nw [lindex $stripNW $i]; set pw [lindex $stripPW $i]
        place_fet nfet_01v8 XnB${g}_${i} $cx $cyN $nw 1.0
        place_fet pfet_01v8 XpB${g}_${i} $cx $cyP $pw 1.0
    }
}
# --- strip supply jogs (west diff VSS for N, east diff VDD for P) ---
for {set g 0} {$g < 4} {incr g} {
    set base [expr {$g*24}]; set cyN [expr {$base+3.2}]; set cyP [expr {$base+8.7}]
    foreach cx $stripX {
        # N west: cx-0.745 ; P east: cx+0.645
        set xw [expr {$cx-0.745}]; set xe [expr {$cx+0.645}]
        paint_rect metal1 [expr {$xw-0.115}] [expr {$base+0.60}] [expr {$xw+0.115}] $cyN
        paint_rect metal1 [expr {$xe-0.115}] $cyP [expr {$xe+0.115}] [expr {$base+11.30}]
    }
}
# --- strip gate ties (M1 vertical N gate to P gate per inverter) ---
# W5C: stub extends down to base+1.60 to land on w=3 N-gate pad (same as bit-cell NtM fix)
for {set g 0} {$g < 4} {incr g} {
    set base [expr {$g*24}]
    foreach cx $stripX {
        paint_rect metal1 [expr {$cx-0.09}] [expr {$base+1.60}] [expr {$cx+0.09}] [expr {$base+7.60}]
        # M1 stub already from gencell? add gate islands
        box values ${cx}um [expr {$base+2.075}]um ${cx}um [expr {$base+2.075}]um
        # use helper procs for islands
        paint_rect metal2 [expr {$cx-0.15}] [expr {$base+2.075-0.15}] [expr {$cx+0.15}] [expr {$base+2.075+0.15}]
        put_via1 $cx [expr {$base+2.075}]
        paint_rect metal2 [expr {$cx-0.15}] [expr {$base+7.60-0.15}] [expr {$cx+0.15}] [expr {$base+7.60+0.15}]
        put_via1 $cx [expr {$base+7.60}]
    }
}
# --- strip output trunks (M2 distinct y per inverter) + M3 drains ---
for {set g 0} {$g < 4} {incr g} {
    set base [expr {$g*24}]
    for {set i 0} {$i < 7} {incr i} {
        set cx [lindex $stripX $i]
        set yout [expr {$base+3.90 + $i*0.50}]
        set xn_d [expr {$cx+0.645}]; set xp_d [expr {$cx-0.645}]
        # M2 trunk connecting PFET drain (xp_d) to NFET drain (xn_d)
        paint_rect metal2 [expr {$xp_d-0.20}] [expr {$yout-0.14}] [expr {$xn_d+0.20}] [expr {$yout+0.14}]
        # use min/max for orientation
        # M3 verticals
        paint_rect metal3 [expr {$xn_d-0.20}] $yout [expr {$xn_d+0.20}] [expr {$base+3.2}]
        put_via2 $xn_d $yout
        # N drain island via1 already from gencell? need M2 island + via1 at drain
        paint_rect metal2 [expr {$xn_d-0.15}] [expr {$base+3.2-0.15}] [expr {$xn_d+0.15}] [expr {$base+3.2+0.15}]
        put_via1 $xn_d [expr {$base+3.2}]
        put_via2 $xn_d [expr {$base+3.2}]
        paint_rect metal3 [expr {$xp_d-0.20}] $yout [expr {$xp_d+0.20}] [expr {$base+8.7}]
        put_via2 $xp_d $yout
        paint_rect metal2 [expr {$xp_d-0.15}] [expr {$base+8.7-0.15}] [expr {$xp_d+0.15}] [expr {$base+8.7+0.15}]
        put_via1 $xp_d [expr {$base+8.7}]
        put_via2 $xp_d [expr {$base+8.7}]
    }
}
# --- global input spines M3 (sclk, cs_n, rst_n) well west of FET strip (-30.5, -29.5, -28.5) ---
paint_rect metal3 -30.70 -4.0 -30.30 [expr {$AH+2.0}]
paint_rect metal3 -29.70 -4.0 -29.30 [expr {$AH+2.0}]
paint_rect metal3 -28.70 -4.0 -28.30 [expr {$AH+2.0}]
# --- per-group input horizontals M2 + via2 to spines + to gate islands ---
for {set g 0} {$g < 4} {incr g} {
    set base [expr {$g*24}]
    # sclk: N-level y=base+2.075 from spine to pairs 0,1 (-26,-23)
    set ys [expr {$base+2.075}]
    paint_rect metal2 -30.5 [expr {$ys-0.14}] -22.8 [expr {$ys+0.14}]
    put_via2 -30.5 $ys
    # cs: y=base+6.90 (clear of P-gate islands at 7.60) to pair3 (-17) + stub up
    set yc [expr {$base+6.90}]
    paint_rect metal2 -29.5 [expr {$yc-0.14}] -16.8 [expr {$yc+0.14}]
    put_via2 -29.5 $yc
    paint_rect metal2 -17.14 [expr {$yc-0.14}] -16.86 [expr {$base+7.75}]
    # rst: y=base+1.50 to pair5 (-11) + stub up
    set yr [expr {$base+1.50}]
    paint_rect metal2 -28.5 [expr {$yr-0.14}] -10.8 [expr {$yr+0.14}]
    put_via2 -28.5 $yr
    paint_rect metal2 -11.14 [expr {$yr-0.14}] -10.86 [expr {$base+2.225}]
    # mid connections via M3 at midpoints (clear of drain M3 by 0.45um)
    # sclk_mid: pair1(-23) out ymid1 -> mid x -21.5 -> pair2(-20) N-gate y2.075
    set ymid1 [expr {$base+3.90+1*0.50}]
    paint_rect metal2 -23.0 [expr {$ymid1-0.14}] -21.5 [expr {$ymid1+0.14}]
    paint_rect metal2 -21.5 [expr {$base+2.075-0.14}] -20.0 [expr {$base+2.075+0.14}]
    m3vert -21.5 $ymid1 [expr {$base+2.075}]
    put_via2 -21.5 $ymid1
    put_via2 -21.5 [expr {$base+2.075}]
    # cs_mid: pair3(-17) out ymid3 -> mid x -15.5 -> pair4(-14) P-gate y7.60
    set ymid3 [expr {$base+3.90+3*0.50}]
    paint_rect metal2 -17.0 [expr {$ymid3-0.14}] -15.5 [expr {$ymid3+0.14}]
    paint_rect metal2 -15.5 [expr {$base+7.60-0.14}] -14.0 [expr {$base+7.60+0.14}]
    m3vert -15.5 $ymid3 [expr {$base+7.60}]
    put_via2 -15.5 $ymid3
    put_via2 -15.5 [expr {$base+7.60}]
    # rst_mid: pair5(-11) out ymid5 -> mid x -9.5 -> pair6(-8) N-gate y2.075
    set ymid5 [expr {$base+3.90+5*0.50}]
    paint_rect metal2 -11.0 [expr {$ymid5-0.14}] -9.5 [expr {$ymid5+0.14}]
    paint_rect metal2 -9.5 [expr {$base+2.075-0.14}] -8.0 [expr {$base+2.075+0.14}]
    m3vert -9.5 $ymid5 [expr {$base+2.075}]
    put_via2 -9.5 $ymid5
    put_via2 -9.5 [expr {$base+2.075}]
}
# --- buffered outputs to array: 4 M3 verticals in gap x=-4.5,-3.5,-2.5,-1.5 ---
# mapping: sclkb(pair0 yout0) -> x-4.5 ; sclk_buf(pair2 yout2) -> x-3.5 ; cs_buf(pair4) -> x-2.5 ; rst_buf(pair6) -> x-1.5
for {set g 0} {$g < 4} {incr g} {
    set base [expr {$g*24}]
    set y0 [expr {$base+3.90+0*0.50}]; set y2 [expr {$base+3.90+2*0.50}]
    set y4 [expr {$base+3.90+4*0.50}]; set y6 [expr {$base+3.90+6*0.50}]
    # M3 verticals spanning 2 rows with 1.6um vertical gap between adjacent groups
    m3vert -4.5 [expr {$base+0.8}] [expr {$base+23.2}]
    m3vert -3.5 [expr {$base+0.8}] [expr {$base+23.2}]
    m3vert -2.5 [expr {$base+0.8}] [expr {$base+23.2}]
    m3vert -1.5 [expr {$base+0.8}] [expr {$base+23.2}]
    # M2 links from pair outputs to verticals
    paint_rect metal2 -26.0 [expr {$y0-0.14}] -4.5 [expr {$y0+0.14}]
    put_via2 -4.5 $y0
    paint_rect metal2 -20.0 [expr {$y2-0.14}] -3.5 [expr {$y2+0.14}]
    put_via2 -3.5 $y2
    paint_rect metal2 -14.0 [expr {$y4-0.14}] -2.5 [expr {$y4+0.14}]
    put_via2 -2.5 $y4
    paint_rect metal2 -8.0 [expr {$y6-0.14}] -1.5 [expr {$y6+0.14}]
    put_via2 -1.5 $y6
    # M2 stubs to array rows (exact cell trunk coordinates)
    for {set k 0} {$k < 2} {incr k} {
        set r [expr {$g*2+$k}]
        set ysclk [expr {$r*$CH+1.60}]; set ysb [expr {$r*$CH+1.10}]
        set ycs [expr {$r*$CH+4.72}]; set yrst [expr {$r*$CH+5.24}]
        paint_rect metal2 -4.5 [expr {$ysb-0.14}] 0.8 [expr {$ysb+0.14}]
        put_via2 -4.5 $ysb
        paint_rect metal2 -3.5 [expr {$ysclk-0.14}] 0.8 [expr {$ysclk+0.14}]
        put_via2 -3.5 $ysclk
        paint_rect metal2 -2.5 [expr {$ycs-0.14}] 0.8 [expr {$ycs+0.14}]
        put_via2 -2.5 $ycs
        paint_rect metal2 -1.5 [expr {$yrst-0.14}] 0.8 [expr {$yrst+0.14}]
        put_via2 -1.5 $yrst
    }
}
# --- W5C skew kill: full-height common M3 verticals merge the 4 per-group
# segments into single nets (same x, y inside bbox; bbox/pins unchanged).
# All 4 groups' sbuf/sclkb/cbuf/rbuf outputs in parallel -> group skew = wire
# RC only (tens of ps). Mid nets likewise merged.
m3vert -4.5 0.8 95.2
m3vert -3.5 0.8 95.2
m3vert -2.5 0.8 95.2
m3vert -1.5 0.8 95.2
m3vert -21.5 2.0 76.5
m3vert -15.5 5.4 79.6
m3vert -9.5 2.0 78.5
# --- cfg escapes: M3 horiz per bit + M4 vert per column ---
# x choices per row-in-group: rows 0..3 south reuse, rows 4..7 north reuse
for {set r 0} {$r < $NY} {incr r} {
    set yh [expr {$r*$CH+11.50}]
    # escape x index: r%4 -> 0..3 maps to 1.5,3.0,4.5,6.0
    set idx [expr {$r%4}]
    set xoff [lindex {1.5 3.0 4.5 6.0} $idx]
    for {set c 0} {$c < $NX} {incr c} {
        set xcfg [expr {$c*$CW+37.755}]
        set xe [expr {$c*$CW+$xoff}]
        paint_rect metal3 $xe $yh $xcfg [expr {$yh+0.40}]
        put_via3 $xe [expr {$yh+0.20}]
    }
}
# M4 verticals per column per xoff (shared north/south? separate segments to avoid M4-M4 crossing with horiz? horiz are M3 so safe)
for {set c 0} {$c < $NX} {incr c} {
    foreach xoff {1.5 3.0 4.5 6.0} {
        set xe [expr {$c*$CW+$xoff}]
        # south segment: y=-2 to y=3*12+11.5=47.5 (covers rows0-3 horizontals at 11.5,23.5,35.5,47.5)
        # north segment: y=4*12+11.5=59.5 to y=AH+2=98
        m4vert $xe -2.0 47.70
        m4vert $xe 59.30 [expr {$AH+2.0}]
    }
}
# --- mosi/miso stubs + ports (exact cell y=6.70, clear of x=-1.5 rst_buf) ---
paint_rect metal2 -0.8 6.56 0.8 6.84
paint_rect metal2 $AW  [expr {7*$CH+6.56}] [expr {$AW+2.0}] [expr {7*$CH+6.84}]
# --- external control ports on M3 spines (south) ---
put_port sclk metal3 -30.70 -4.0 -30.30 -1.0 1
put_port mosi metal2 -0.8 6.56 0.4 6.84 2
put_port miso metal2 $AW [expr {7*$CH+6.56}] [expr {$AW+0.8}] [expr {7*$CH+6.84}] 3
put_port cs_n metal3 -29.70 -4.0 -29.30 -1.0 4
put_port rst_n metal3 -28.70 -4.0 -28.30 -1.0 5
put_port vdd metal3 -6.70 -4.0 -6.30 -1.0 6
put_port vss metal3 -5.70 -4.0 -5.30 -1.0 7
# --- cfg ports: 56 south (rows0-3), 56 north (rows4-7) on M4 ---
set pidx 8
for {set i 0} {$i < 112} {incr i} {
    set r [expr {$i/14}]; set c [expr {$i%14}]
    set idx [expr {$r%4}]; set xoff [lindex {1.5 3.0 4.5 6.0} $idx]
    set xe [expr {$c*$CW+$xoff}]
    if {$r < 4} {
        put_port cfg_${i} metal4 [expr {$xe-0.20}] -2.0 [expr {$xe+0.20}] -0.5 $pidx
    } else {
        put_port cfg_${i} metal4 [expr {$xe-0.20}] [expr {$AH+0.5}] [expr {$xe+0.20}] [expr {$AH+2.0}] $pidx
    }
    incr pidx
}
save spi_config_112b_v2.mag
drc style drc(full)
drc check
drc catchup
puts "=== spi_config_112b_v2 DRC ==="
drc count total
select top cell
set fh [open "drc_top_v2.txt" w]
foreach {why boxes} [drc listall why] {
    puts "  TOP_DRC ([llength $boxes]): $why | sample=[lindex $boxes 0]"
    puts $fh "WHY: $why COUNT=[llength $boxes]"
    foreach b $boxes { puts $fh "  B [expr {[lindex $b 0]/200.0}] [expr {[lindex $b 1]/200.0}] [expr {[lindex $b 2]/200.0}] [expr {[lindex $b 3]/200.0}]" }
}
close $fh
extract all
ext2spice lvs
ext2spice hierarchy off
ext2spice subcircuit top on
ext2spice -o spi_config_112b_v2_lvs.spice
ext2spice hierarchy on
ext2spice cthresh 0
ext2spice rthresh 0
ext2spice -o spi_config_112b_v2_pex.spice
gds write spi_config_112b_v2.gds
puts "=== spi_config_112b_v2 done ==="
quit -noprompt
