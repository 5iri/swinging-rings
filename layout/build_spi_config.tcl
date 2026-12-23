# ============================================================================
# build_spi_config.tcl — Wave 3 Agent A2 — top-level assemblies (FLAT LVS)
# spi_config_112b : 4 rows x 28 abutted spi_bit_cell, inter-row M2/M3 jogs
# readout_sr_16b : 16 abutted spi_bit_cell shift chain (seam stitch)
# Extraction flattened (ext2spice hierarchy off); refs generated flat by script.
# ============================================================================

proc paint_rect {layer x1 y1 x2 y2} {
    set xa [expr {min($x1, $x2)}]
    set xb [expr {max($x1, $x2)}]
    set ya [expr {min($y1, $y2)}]
    set yb [expr {max($y1, $y2)}]
    box values ${xa}um ${ya}um ${xb}um ${yb}um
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

load spi_bit_cell

# ============================================================================
# PART A: spi_config_112b  (1064 x 48 um)
# ============================================================================
cellname create spi_config_112b
load spi_config_112b

set CW 38.0
set CH 12.0
set NX 28
set NY 4
set AW [expr {$CW * $NX}]
set AH [expr {$CH * $NY}]

for {set r 0} {$r < $NY} {incr r} {
    for {set c 0} {$c < $NX} {incr c} {
        set ix [expr {$c * $CW}]
        set iy [expr {$r * $CH + 0.2}]
        box values ${ix}um ${iy}um [expr {$ix + $CW}]um [expr {$iy + $CH}]um
        getcell spi_bit_cell
    }
}

# --- intra-row seam stitch (q/d ports touch; reinforce) ---
for {set r 0} {$r < $NY} {incr r} {
    set yq [expr {$r * $CH + 6.70}]
    for {set c 0} {$c < [expr {$NX - 1}]} {incr c} {
        set xe [expr {($c + 1) * $CW}]
        paint_rect metal2 [expr {$xe - 0.8}] [expr {$yq - 0.14}] [expr {$xe + 0.8}] [expr {$yq + 0.14}]
    }
}

# --- inter-row hops: rowN.q(east) -> M2 stub -> M3 riser -> jog south -> riser -> rowN+1.d ---
# (paint_rect normalizes coords; yj is below rowN+1, yd is rowN+1 d port y)
for {set r 0} {$r < [expr {$NY - 1}]} {incr r} {
    set yq [expr {$r * $CH + 6.70}]
    set yd [expr {($r + 1) * $CH + 6.70}]
    set yj [expr {($r + 1) * $CH - 1.50}]
    paint_rect metal2 [expr {$AW - 0.8}] [expr {$yq - 0.14}] [expr {$AW + 0.7}] [expr {$yq + 0.14}]
    put_via2 [expr {$AW + 0.5}] $yq
    paint_rect metal3 [expr {$AW + 0.3}] $yq [expr {$AW + 0.7}] $yj
    put_via2 [expr {$AW + 0.5}] $yj
    paint_rect metal2 -0.5 [expr {$yj - 0.14}] [expr {$AW + 0.5}] [expr {$yj + 0.14}]
    paint_rect metal3 -0.5 $yj -0.1 $yd
    paint_rect metal2 -0.5 [expr {$yd - 0.14}] 0.8 [expr {$yd + 0.14}]
    put_via2 -0.3 $yd
    put_via2 -0.3 $yj
}

# --- west clock spine (M3) + M2 stubs + via2s to row west ports ---
set i 0
foreach {sx net py} {-4.1 sclk 1.60  -3.3 sclkb 1.10  -2.5 cs_latch 4.72  -1.7 rst_n 5.20} {
    paint_rect metal3 [expr {$sx - 0.2}] -2.0 [expr {$sx + 0.2}] [expr {$AH + 2.0}]
    for {set r 0} {$r < $NY} {incr r} {
        set yy [expr {$r * $CH + $py}]
        paint_rect metal2 $sx [expr {$yy - 0.14}] 0.8 [expr {$yy + 0.14}]
        put_via2 $sx $yy
    }
    incr i
}

# --- west power spines (M3, OUTSIDE array) + per-row M2 jogs + stacked vias ---
paint_rect metal3 -6.3 -2.0 -5.9 [expr {$AH + 2.0}]
paint_rect metal3 -5.3 -2.0 -4.9 [expr {$AH + 2.0}]
for {set r 0} {$r < $NY} {incr r} {
    set yvdd [expr {$r * $CH + 11.30}]
    set yvss [expr {$r * $CH + 0.60}]
    paint_rect metal2 -6.3 [expr {$yvdd - 0.14}] 0.4 [expr {$yvdd + 0.14}]
    put_via1 0.2 $yvdd
    put_via2 -6.1 $yvdd
    paint_rect metal2 -5.5 [expr {$yvss - 0.14}] 0.4 [expr {$yvss + 0.14}]
    put_via1 0.2 $yvss
    put_via2 -5.1 $yvss
}

# --- ports (paint stub metal first so labels sit on metal) ---
paint_rect metal2 -0.8 6.56 0.4 6.84
put_port mosi metal2 -0.8 6.56 0.4 6.84 1
paint_rect metal2 [expr {$AW - 0.4}] [expr {($NY - 1) * $CH + 6.56}] [expr {$AW + 0.8}] [expr {($NY - 1) * $CH + 6.84}]
put_port sout metal2 [expr {$AW - 0.4}] [expr {($NY - 1) * $CH + 6.56}] [expr {$AW + 0.8}] [expr {($NY - 1) * $CH + 6.84}] 2
put_port sclk metal3 -4.3 -2.0 -3.9 0.5 3
put_port sclkb metal3 -3.5 -2.0 -3.1 0.5 4
put_port cs_latch metal3 -2.7 -2.0 -2.3 0.5 5
put_port rst_n metal3 -1.9 -2.0 -1.5 0.5 6
put_port vdd metal3 -6.5 -2.0 -5.7 0.5 7
put_port vss metal3 -5.5 -2.0 -4.7 0.5 8

save spi_config_112b.mag
drc style drc(full)
drc check
drc catchup
puts "=== spi_config_112b DRC ==="
drc count total
select top cell
set fh [open "drc_top112.txt" w]
foreach {why boxes} [drc listall why] {
    puts "  TOP112_DRC ([llength $boxes]): $why | sample=[lindex $boxes 0]"
    puts $fh "WHY: $why COUNT=[llength $boxes]"
    foreach b $boxes {
        puts $fh "  B [expr {[lindex $b 0]/200.0}] [expr {[lindex $b 1]/200.0}] [expr {[lindex $b 2]/200.0}] [expr {[lindex $b 3]/200.0}]"
    }
}
close $fh

extract all
ext2spice lvs
ext2spice hierarchy off
ext2spice subcircuit top on
ext2spice -o spi_config_112b_lvs.spice
gds write spi_config_112b.gds
puts "=== spi_config_112b done ==="

# ============================================================================
# PART B: readout_sr_16b
# ============================================================================
cellname create readout_sr_16b
load readout_sr_16b

set NX2 16
set AW2 [expr {$CW * $NX2}]
for {set c 0} {$c < $NX2} {incr c} {
    set ix [expr {$c * $CW}]
    box values ${ix}um 0.2um [expr {$ix + $CW}]um [expr {0.2 + $CH}]um
    getcell spi_bit_cell
}
for {set c 0} {$c < [expr {$NX2 - 1}]} {incr c} {
    set xe [expr {($c + 1) * $CW}]
    paint_rect metal2 [expr {$xe - 0.8}] 6.56 [expr {$xe + 0.8}] 6.84
}

paint_rect metal2 -0.8 6.56 0.4 6.84
put_port sin metal2 -0.8 6.56 0.4 6.84 1
paint_rect metal2 [expr {$AW2 - 0.4}] 6.56 [expr {$AW2 + 0.8}] 6.84
put_port sout metal2 [expr {$AW2 - 0.4}] 6.56 [expr {$AW2 + 0.8}] 6.84 2
paint_rect metal2 -0.8 1.46 0.4 1.74
put_port sclk metal2 -0.8 1.46 0.4 1.74 3
paint_rect metal2 -0.8 0.96 0.4 1.24
put_port sclkb metal2 -0.8 0.96 0.4 1.24 4
paint_rect metal2 -0.8 4.58 0.4 4.86
put_port cs_latch metal2 -0.8 4.58 0.4 4.86 5
paint_rect metal2 -0.8 5.06 0.4 5.34
put_port rst_n metal2 -0.8 5.06 0.4 5.34 6
paint_rect metal1 -0.8 10.90 0.4 11.70
put_port vdd metal1 -0.8 10.90 0.4 11.70 7
paint_rect metal1 -0.8 0.20 0.4 1.00
put_port vss metal1 -0.8 0.20 0.4 1.00 8

save readout_sr_16b.mag
drc check
drc catchup
puts "=== readout_sr_16b DRC ==="
drc count total

extract all
ext2spice lvs
ext2spice hierarchy off
ext2spice subcircuit top on
ext2spice -o readout_sr_16b_lvs.spice
gds write readout_sr_16b.gds
puts "=== readout_sr_16b done ==="
