# ============================================================================
# W4 A3: ro_bit_cell (HIERARCHICAL) — 2:1 mux strip + spi_bit_cell core.
# Mux (6 FETs, x -14..0): par_load=1 selects d_par, par_load=0 selects
# s_in -> mx. mx feeds core d_in. Core (25 FETs, W3-proven): master-slave
# DFF + async rst_n; shadow tied off (cs_latch=vss), cfg_out NC (documented).
# H=12. Pins: d_par s_in par_load sclk sclkb rst_n q_out vdd vss.
# Verified patterns: stacked vias; M2 one-y-per-net (gaps>=0.2);
# M3 verticals (0.40, gaps>=0.35, y-disjoint colinear ok);
# N-gate M1 verticals where M3 would clash; M1 gaps>=0.17.
# M2 tracks: sclk 1.60 | sclkb 1.10 | par_load 9.38 (strip bus) | plb 4.80 | mx 5.95 |
#   s_in 6.70 (west stub) | rst_n 5.40 (strip bus joins core bus) | q 6.20 (core) |
#   mx-link stub 6.70 (x-0.5..0.8)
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
proc place_fet {devtype instname cx cy w l} {
    box values 0um 0um 0um 0um
    magic::gencell sky130::sky130_fd_pr__${devtype} $instname \
        w $w l $l nf 1 m 1 guard 0 topc 0 botc 1 conn_gates 0 \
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
    set cur_cy [expr {$y2 - ($w / 2.0 + $pad)}]
    move e [expr {$cx - $cur_cx}]um
    move n [expr {$cy - $cur_cy}]um
    select clear
}
proc m2trunk {y x1 x2} {
    paint_rect metal2 $x1 [expr {$y - 0.14}] $x2 [expr {$y + 0.14}]
}
proc m3vert {x y1 y2} {
    paint_rect metal3 [expr {$x - 0.20}] $y1 [expr {$x + 0.20}] $y2
}
proc gate_island {x y} {
    paint_rect metal2 [expr {$x - 0.15}] [expr {$y - 0.15}] [expr {$x + 0.15}] [expr {$y + 0.15}]
    put_via1 $x $y
}

# --- load proven core from GDS ---
load spi_bit_cell

# ============================================================================
cellname create ro_bit_cell
load ro_bit_cell

set X0 -14.0
set cyN 3.2
set cyP 8.7

# --- core instance (0,0)-(38,12) ---
box values 0um 0.2um 38.0um 12.2um
getcell spi_bit_cell

# --- mux strip nwell + rails (extend west) ---
paint_rect nwell $X0 5.70 0.0 12.0
paint_rect metal1 $X0 10.90 0.0 11.70
paint_rect nsd    -13.5 11.05 -0.5 11.55
paint_rect li     -13.4 11.10 -0.6 11.50
for {set tx -12.0} {$tx <= -0.01} {set tx [expr {$tx + 1.0}]} {
    paint_rect nsc  [expr {$tx - 0.085}] 11.215 [expr {$tx + 0.085}] 11.385
    box values [expr {$tx - 0.085}]um 11.215um [expr {$tx + 0.085}]um 11.385um
    sky130::mcon_draw horz
}
paint_rect metal1 $X0 0.20 0.0 1.00
paint_rect psd    -13.5 0.35 -0.5 0.85
paint_rect li     -13.4 0.40 -0.6 0.80
for {set tx -12.0} {$tx <= -0.01} {set tx [expr {$tx + 1.0}]} {
    paint_rect psc  [expr {$tx - 0.085}] 0.515 [expr {$tx + 0.085}] 0.685
    box values [expr {$tx - 0.085}]um 0.515um [expr {$tx + 0.085}]um 0.685um
    sky130::mcon_draw horz
}

# --- Mux devices: pl inv (-11.2), TG1 d_par (-8.4), TG2 s_in (-5.6) ---
place_fet nfet_01v8 Xn_pl  -11.2 $cyN 1.0 1.0
place_fet nfet_01v8 Xn_m1   -8.4 $cyN 1.0 1.0
place_fet nfet_01v8 Xn_m2   -5.6 $cyN 1.0 1.0
place_fet pfet_01v8 Xp_pl  -11.2 $cyP 2.0 1.0
place_fet pfet_01v8 Xp_m1   -8.4 $cyP 2.0 1.0
place_fet pfet_01v8 Xp_m2   -5.6 $cyP 2.0 1.0

# --- supplies: N xd0->VSS (west; TG devices excluded - both sides signal) ---
# (jog narrowed eastward for gate-strap clearance)
foreach xd {-11.845} {
    paint_rect metal1 [expr {$xd - 0.20}] 1.00 [expr {$xd - 0.03}] $cyN
}
# --- P xd1->VDD (east; TG devices excluded) ---
foreach xd {-10.555} {
    paint_rect metal1 [expr {$xd - 0.115}] $cyP [expr {$xd + 0.115}] 10.90
}

# --- M2 trunks in strip ---
m2trunk 1.60 $X0 0.0      ;# sclk (join core bus)
m2trunk 1.10 $X0 0.0      ;# sclkb (join core bus)
m2trunk 4.80 -12.5 -3.0   ;# plb
m2trunk 5.95 -12.5 0.8    ;# mx (to core d_in via M3 link)
m2trunk 6.70 -14.0 -2.0   ;# s_in (west chain)
paint_rect metal2 -14.0 5.26 0.8 5.54    ;# rst_n (strip; joins core rst bus by overlap)
paint_rect metal2 -14.0 9.24 0.8 9.52    ;# par_load (strip bus; gates via M1 verticals)
paint_rect metal2 -0.5 6.56 0.8 6.84   ;# mx->core-d_in stub
m3vert 0.4 5.95 6.70
put_via2 0.4 5.95
put_via2 0.4 6.70

# --- plb taps: Xpl N EAST (-10.555), Xpl P WEST (-11.845) ---
paint_rect metal1 -10.85 2.90 -10.25 3.50
put_via1 -10.555 3.26
put_via2 -10.555 3.26
paint_rect metal2 -10.72 3.00 -10.38 3.55
m3vert -10.555 3.26 4.80
put_via2 -10.555 4.80
# NOP (was VDD short) # paint_rect metal1 -12.15 10.80 -11.55 11.10
put_via1 -11.845 8.70
put_via2 -11.845 8.70
paint_rect metal2 -12.02 8.55 -11.68 8.85
m3vert -11.845 8.70 4.80
put_via2 -11.845 4.80
# --- mx taps: Xmx1 (mx -9.045 / d_par -7.755) N+P; Xmx2 (mx -6.245 / s_in -4.955) N+P ---
paint_rect metal1 -9.25 2.90 -8.75 3.50
put_via1 -9.045 3.26
put_via2 -9.045 3.26
paint_rect metal2 -9.22 3.00 -8.88 3.55
m3vert -9.045 3.26 5.95
put_via2 -9.045 5.95
# NOP (was VDD short) # paint_rect metal1 -9.35 10.80 -8.75 11.10
put_via1 -9.045 8.70
put_via2 -9.045 8.70
paint_rect metal2 -9.22 8.55 -8.88 8.85
m3vert -9.045 8.70 5.95
paint_rect metal1 -8.05 2.90 -7.45 3.50
put_via1 -7.755 3.26
put_via2 -7.755 3.26
paint_rect metal2 -7.93 3.00 -7.59 3.55
# NOP (was VDD short) # paint_rect metal1 -8.05 10.80 -7.45 11.10
put_via1 -7.755 8.70
put_via2 -7.755 8.70
paint_rect metal2 -7.93 8.55 -7.59 8.85
m3vert -7.755 3.26 12.15
put_via2 -7.755 3.26
# (top is M3 port label; no via needed)
paint_rect metal1 -6.55 2.90 -5.95 3.50
put_via1 -6.245 3.26
put_via2 -6.245 3.26
paint_rect metal2 -6.42 3.00 -6.08 3.55
m3vert -6.245 3.26 5.95
put_via2 -6.245 5.95
# NOP (was VDD short) # paint_rect metal1 -6.55 10.80 -5.95 11.10
put_via1 -6.245 8.70
put_via2 -6.245 8.70
paint_rect metal2 -6.42 8.55 -6.08 8.85
m3vert -6.245 8.70 5.95
paint_rect metal1 -5.25 2.90 -4.65 3.50
put_via1 -4.955 3.26
put_via2 -4.955 3.26
paint_rect metal2 -5.13 3.00 -4.79 3.55
# NOP (was VDD short) # paint_rect metal1 -5.25 10.80 -4.65 11.10
put_via1 -4.955 8.70
put_via2 -4.955 8.70
paint_rect metal2 -5.13 8.55 -4.79 8.85
m3vert -4.955 3.26 10.95
put_via2 -4.955 3.26
put_via2 -4.955 6.70
# removed dangling via2 -4.955 10.95 (no M2; port is M3)

# --- Gate taps ---
# N stubs (verbatim spi_bit)
foreach gx {-11.2 -8.4 -5.6} {
    paint_rect metal1 [expr {$gx - 0.09}] 2.075 [expr {$gx + 0.09}] 2.55
    gate_island $gx 2.075
}
# P stubs (Xmx1P custom below; others verbatim)
foreach gx {-11.2 -5.6} {
    paint_rect metal1 [expr {$gx - 0.09}] 6.90 [expr {$gx + 0.09}] 7.60
    gate_island $gx 7.60
}
# Xmx1P stub (shifted west for N-vertical clearance)
paint_rect metal1 -8.65 6.90 -8.47 7.60
gate_island -8.4 7.60
# XplN (par_load): M1 vertical to par_load bus @9.38 (split at island bridge 7.47..7.73)
paint_rect metal1 -11.40 2.55 -11.11 7.47
paint_rect metal1 -11.40 7.47 -11.02 7.73
paint_rect metal1 -11.40 7.73 -11.11 9.25
paint_rect metal1 -11.40 9.25 -11.02 9.51
paint_rect metal1 -11.40 9.51 -11.11 9.52
put_via1 -11.2 9.38
# XplP (par_load): stub merges into XplN vertical (same net, same x)
# Xmx1N (par_load): gate jog (shared, y2.00..2.15) + M1 vertical to par_load bus @9.38
paint_rect metal1 -8.49 2.075 -8.31 2.55
gate_island -8.4 2.075
paint_rect metal1 -8.49 2.00 -6.80 2.15
paint_rect metal1 -7.20 2.15 -6.91 9.25
paint_rect metal1 -7.20 9.25 -6.82 9.51
paint_rect metal1 -7.20 9.51 -6.91 9.52
put_via1 -7.0 9.38
# Xmx1P (plb): M1 vertical -8.61 (4.80->7.60) + via1 to plb trunk
paint_rect metal1 -8.70 4.80 -8.52 7.60
put_via1 -8.6 4.80
# Xmx2N (plb): M1 vertical -5.6 (2.55->4.94) + via1 to plb trunk
paint_rect metal1 -5.80 2.55 -5.51 4.94
put_via1 -5.6 4.80
# Xmx2P (par_load): M1 vertical to par_load bus @9.38 (joins P stub at 6.90..7.60)
paint_rect metal1 -5.69 6.90 -5.51 7.47
paint_rect metal1 -5.78 7.47 -5.42 7.73
paint_rect metal1 -5.69 7.73 -5.51 9.25
paint_rect metal1 -5.78 9.25 -5.42 9.51
paint_rect metal1 -5.69 9.51 -5.51 9.52
put_via1 -5.6 9.38

# --- cs_latch tie to VSS (core shadow off): M1 from core cs port down to rail + via to port
paint_rect metal1 0.30 1.00 0.50 4.72
put_via1 0.40 4.65

# --- Cell ports (order must match ref LVS subckt) ---
put_port d_par    metal3 -7.955 11.60 -7.555 12.00 1
put_port s_in     metal2 -14.0 6.56 -13.2 6.84 2
put_port par_load metal2 -14.0 9.24 -13.2 9.52 3
put_port sclk     metal2 -14.0 1.46 -13.2 1.74 4
put_port sclkb    metal2 -14.0 0.96 -13.2 1.24 5
put_port rst_n    metal2 -14.0 5.26 -13.2 5.54 6
paint_rect metal2 37.2 6.56 38.0 6.84
put_port q_out    metal2 37.2 6.56 38.0 6.84 7
put_port vdd      metal1 -14.0 10.90 -13.2 11.70 8
put_port vss      metal1 -14.0 0.20 -13.2 1.00 9

save ro_bit_cell.mag
# persist gencell variant subcells so extract/GDS resolve in fresh dirs
foreach c [cellname list] {
    catch {load $c}
    catch {save $c}
}
load ro_bit_cell
select top cell
drc style drc(full)
drc check
drc catchup
puts "=== ro_bit_cell DRC ==="
drc count total
select top cell
set ::dbf [open "drc_ro_boxes.log" w]
foreach {why boxes} [drc listall why] {
    puts "  RO_DRC ([llength $boxes]): $why | sample=[lindex $boxes 0]"
    puts $::dbf "RULE: $why N=[llength $boxes]"
    foreach b $boxes { puts $::dbf "  $b" }
}
close $::dbf

extract all
ext2spice lvs
ext2spice hierarchy off
ext2spice subcircuit top on
ext2spice -o ro_bit_cell_lvs.spice
ext2spice hierarchy off
ext2spice cthresh 0
ext2spice rthresh 0
ext2spice -o ro_bit_cell_pex.spice

gds write ro_bit_cell.gds
puts "=== ro_bit_cell done ==="
