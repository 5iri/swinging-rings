# ============================================================================
# W4 A3: readout_sr_16b_v2 — 16x ro_bit_cell abutted shift chain + par_load bus.
# Cell ro_bit_cell spans x -14..38 (52um), y 0..12. Place origin at (Xi, 0.2)
# via box (Xi,0.2) so content lands Xi..Xi+52 (getcell aligns bbox lower-left).
# Chain: cell[i].q_out (Xi+51.2..52) touches cell[i+1].s_in (Xi+52..52.8).
# sclk/sclkb/rst_n continuous by abutment (strip+core same-y buses); reinforce
# seams on M2 (same net both sides). par_load: M2 bus @8.10 full width +
# via1 down to each cell XplN M1 vertical (rel -11.4..-11.11 -> abs Xi+2.6..2.89).
# d_par: per-cell M3 north ports. s_in west, sout east, clocks/rst west.
# Pin order (ref): d0..d15 s_in sout sclk sclkb par_load rst_n vdd vss (24).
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
proc put_port {name layer x1 y1 x2 y2 port_idx} {
    box values ${x1}um ${y1}um ${x2}um ${y2}um
    label $name c $layer
    port make $port_idx
}

load ro_bit_cell

cellname create readout_sr_16b_v2
load readout_sr_16b_v2

set NX 16
set CW 52.0
set AW [expr {$CW * $NX}]

# --- instances: box (Xi,0.2) so bbox (-14..38 rel) lands (Xi..Xi+52) ---
for {set c 0} {$c < $NX} {incr c} {
    set ox [expr {$c * $CW}]
    box values ${ox}um 0.2um ${ox}um 0.2um
    getcell ro_bit_cell
}

# --- par_load M2 bus @8.10 (7.96..8.24) full width + via1 to XplN verticals ---
paint_rect metal2 0.0 7.96 $AW 8.24
for {set c 0} {$c < $NX} {incr c} {
    set vx [expr {$c * $CW + 2.75}]
    put_via1 $vx 8.10
}

# --- seam stitch (same-net reinforcement at abutted edges) ---
# (rst stitch widened west to xe-1.2 to overlap core via-pad slivers at xe-0.86)
for {set c 0} {$c < [expr {$NX - 1}]} {incr c} {
    set xe [expr {($c + 1) * $CW}]
    paint_rect metal2 [expr {$xe - 0.8}] 6.56 [expr {$xe + 0.8}] 6.84
    paint_rect metal2 [expr {$xe - 0.8}] 1.46 [expr {$xe + 0.8}] 1.74
    paint_rect metal2 [expr {$xe - 0.8}] 0.96 [expr {$xe + 0.8}] 1.24
    paint_rect metal2 [expr {$xe - 1.2}] 5.26 [expr {$xe + 0.8}] 5.54
}

# --- west stubs (reinforce; already metal from cell0, extend to edge) ---
paint_rect metal2 -0.8 6.56 0.8 6.84
paint_rect metal2 -0.8 1.46 0.8 1.74
paint_rect metal2 -0.8 0.96 0.8 1.24
paint_rect metal2 -0.8 5.26 0.8 5.54
paint_rect metal1 -0.8 10.90 0.8 11.70
paint_rect metal1 -0.8 0.20 0.8 1.00
# --- east sout stub ---
paint_rect metal2 [expr {$AW - 0.8}] 6.56 [expr {$AW + 0.8}] 6.84

# --- north d_par stubs (M3 @Xi+6.245, y 11.6..12.4; cell riser at +6.245 abs) ---
for {set c 0} {$c < $NX} {incr c} {
    set xd [expr {$c * $CW + 6.245}]
    paint_rect metal3 [expr {$xd - 0.2}] 11.6 [expr {$xd + 0.2}] 12.4
}

# --- ports (order must match ref) ---
for {set c 0} {$c < $NX} {incr c} {
    set xd [expr {$c * $CW + 6.245}]
    put_port d$c metal3 [expr {$xd - 0.2}] 11.6 [expr {$xd + 0.2}] 12.4 [expr {$c + 1}]
}
put_port s_in     metal2 -0.8 6.56 0.8 6.84 17
put_port sout     metal2 [expr {$AW - 0.8}] 6.56 [expr {$AW + 0.8}] 6.84 18
put_port sclk     metal2 -0.8 1.46 0.8 1.74 19
put_port sclkb    metal2 -0.8 0.96 0.8 1.24 20
put_port par_load metal2 -0.8 7.96 0.8 8.24 21
put_port rst_n    metal2 -0.8 5.26 0.8 5.54 22
put_port vdd      metal1 -0.8 10.90 0.8 11.70 23
put_port vss      metal1 -0.8 0.20 0.8 1.00 24

save readout_sr_16b_v2.mag
# persist gencell variant subcells so extract/GDS resolve in fresh dirs
foreach c [cellname list] {
    catch {load $c}
    catch {save $c}
}
load readout_sr_16b_v2
select top cell
drc style drc(full)
drc check
drc catchup
puts "=== readout_sr_16b_v2 DRC ==="
drc count total
select top cell
set ::dbf [open "drc_top16_boxes.log" w]
foreach {why boxes} [drc listall why] {
    puts "  TOP16_DRC ([llength $boxes]): $why | sample=[lindex $boxes 0]"
    puts $::dbf "RULE: $why N=[llength $boxes]"
    foreach b $boxes { puts $::dbf "  $b" }
}
close $::dbf

extract all
ext2spice lvs
ext2spice hierarchy off
ext2spice subcircuit top on
ext2spice -o readout_sr_16b_v2_lvs.spice
ext2spice hierarchy off
ext2spice cthresh 0
ext2spice rthresh 0
ext2spice -o readout_sr_16b_v2_pex.spice

gds write readout_sr_16b_v2.gds
puts "=== readout_sr_16b_v2 done ==="
