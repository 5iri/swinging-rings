set source_dir [file dirname [file normalize [info script]]]
# ============================================================================
# SKY130A tile_edge_cell + dummy_load_cell GDS generator (Magic 8.3 + sky130A)
# Reuses proven v0.2 abutted dummy-flanked coupler_gm_1way (gds read) as the
# analog unit. Direct digital tail-switch gating: plus-bank tails <- en_pos,
# minus-bank tails <- en_neg (clean tail switch, zero DC in code=0).
#   tile_edge_cell  (28 x 46 um): 4x coupler, tails gated by en_pos/en_neg
#   dummy_load_cell (14 x 24 um): 2x coupler, tails tied to vss (OFF match)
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

proc put_via3 {cx cy} {
    box values [expr {$cx - 0.17}]um [expr {$cy - 0.17}]um [expr {$cx + 0.17}]um [expr {$cy + 0.17}]um
    sky130::via3_draw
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

    set pitch [expr {$l + 0.29}]
    set w_act [expr {$nf * $pitch + 0.29}]
    set x_left [expr {$cx - $w_act / 2.0}]
    set xd {}
    for {set k 0} {$k <= $nf} {incr k} {
        lappend xd [expr {$x_left + 0.145 + $k * $pitch}]
    }
    set xg {}
    for {set g 0} {$g < $nf} {incr g} {
        lappend xg [expr {$x_left + 0.29 + $l / 2.0 + $g * $pitch}]
    }
    set y_ch_bot [expr {$cy - $w / 2.0}]
    set y_ch_top [expr {$cy + $w / 2.0}]
    set gate_off [expr {$is_pfet ? 0.32 : 0.275}]
    set y_gate [expr {$botc ? ($y_ch_bot - $gate_off) : ($y_ch_top + $gate_off)}]
    return [dict create xd $xd xg $xg y_gate $y_gate y_bot $y_ch_bot y_top $y_ch_top]
}

# M3 signal tap from coupler west port (x_port) to M4 spine (x_spine) at y_tap
# (M4 spine, 0.40 wide, is the via3 landing -- no extra pad; via2 ties tap to port)
proc tap_to_spine {x_port y_tap x_spine} {
    paint_rect metal3 [expr {min($x_port, $x_spine) - 0.16}] [expr {$y_tap - 0.16}] [expr {max($x_port, $x_spine) + 0.16}] [expr {$y_tap + 0.16}]
    put_via2 $x_port $y_tap
    put_via3 $x_spine $y_tap
}

# --- Import proven v0.2 coupler (built + verified by wave-1 flow) ---
gds read [file join $source_dir coupler_gm_1way.gds]

# ============================================================================
# CELL 1: tile_edge_cell (28.0 x 46.0 um)
# Couplers at ox=3.0, oy = 3 / 13 / 23 / 33 (PlusAB / PlusBA / MinusAB / MinusBA)
# Local coupler pins: ip_a y6.875, ip_b y7.60, in_b y8.40, in_a y9.20, vk y1.625
# ============================================================================
cellname create tile_edge_cell
load tile_edge_cell

set cxx 3.0
box values ${cxx}um 3.2um ${cxx}um 3.2um
getcell coupler_gm_1way
identify CplusAB
box values ${cxx}um 13.2um ${cxx}um 13.2um
getcell coupler_gm_1way
identify CplusBA
box values ${cxx}um 23.2um ${cxx}um 23.2um
getcell coupler_gm_1way
identify CminusAB
box values ${cxx}um 33.2um ${cxx}um 33.2um
getcell coupler_gm_1way
identify CminusBA

set xp 3.25
# --- M4 vertical spines (all four nets identical treatment) ---
paint_rect metal4 0.60 0.00 1.00 44.66
paint_rect metal4 1.50 0.00 1.90 44.66
# P/N balance stub on an (matches ap metal weight for <2% symmetry)
paint_rect metal4 1.50 43.00 12.50 43.40
paint_rect metal4 26.00 10.30 26.40 44.66
paint_rect metal4 26.80 11.10 27.20 43.66
# --- ap taps: C0 gate 9.875, C2 gate 32.20, C1 drain 20.60, C3 drain 40.60 ---
tap_to_spine $xp 9.875 0.80
tap_to_spine $xp 32.20 0.80
tap_to_spine $xp 20.60 0.80
tap_to_spine $xp 40.60 0.80
# --- an taps: C0 gate 12.20, C2 gate 29.875, C1 drain 21.40, C3 drain 41.40 ---
tap_to_spine $xp 12.20 1.70
tap_to_spine $xp 29.875 1.70
tap_to_spine $xp 21.40 1.70
tap_to_spine $xp 41.40 1.70
# --- bp taps: C0 drain 10.60, C1 gate 19.875, C2 drain 30.60, C3 gate 42.20 ---
tap_to_spine $xp 10.60 26.20
tap_to_spine $xp 19.875 26.20
tap_to_spine $xp 30.60 26.20
tap_to_spine $xp 42.20 26.20
# --- bn taps: C0 drain 11.40, C1 gate 22.20, C2 drain 31.40, C3 gate 39.875 ---
tap_to_spine $xp 11.40 27.00
tap_to_spine $xp 22.20 27.00
tap_to_spine $xp 31.40 27.00
tap_to_spine $xp 39.875 27.00

# --- Global VSS rail + substrate tie row (south) ---
paint_rect metal1 0.00 0.20 28.00 1.00
paint_rect psd    0.50 0.35 27.50 0.85
paint_rect li     0.60 0.40 27.40 0.80
for {set tx 1.0} {$tx <= 27.01} {set tx [expr {$tx + 1.0}]} {
    paint_rect psc  [expr {$tx - 0.085}] 0.515 [expr {$tx + 0.085}] 0.685
    box values [expr {$tx - 0.085}]um 0.515um [expr {$tx + 0.085}]um 0.685um
    sky130::mcon_draw horz
}

# --- VSS distribution on M1 (coupler rails strapped to global VSS) ---
paint_rect metal1 12.885 0.20 13.115 14.20
paint_rect metal1 11.00 3.48 13.115 3.72
paint_rect metal1 11.00 13.48 13.115 13.72
paint_rect metal1 13.885 0.20 14.115 34.20
paint_rect metal1 11.00 23.48 14.115 23.72
paint_rect metal1 11.00 33.48 14.115 33.72

# --- Digital tail-switch gating: plus tails <- en_pos, minus tails <- en_neg ---
# (coupler vk rails sit at oy+1.625; en rails merge with them on M2)
paint_rect metal2 3.00 4.465 24.66 4.785
paint_rect metal2 3.00 14.465 24.66 14.785
paint_rect metal2 24.34 0.00 24.66 14.945
paint_rect metal2 3.00 24.465 25.66 24.785
paint_rect metal2 3.00 34.465 25.66 34.785
paint_rect metal2 25.34 0.00 25.66 34.945

# --- vk reserved island (unconnected probe pad, documented NC) ---
paint_rect metal2 11.84 0.00 12.16 2.00

# --- Top-level ports ---
put_port ap      metal4 0.60 0.00 1.00 0.60 1
put_port an      metal4 1.50 0.00 1.90 0.60 2
put_port bp      metal4 26.00 44.34 28.00 44.66 3
put_port bn      metal4 26.80 43.34 28.00 43.66 4
put_port en_pos  metal2 24.34 0.00 24.66 0.60 5
put_port en_neg  metal2 25.34 0.00 25.66 0.60 6
put_port vk      metal2 11.84 0.00 12.16 0.60 7
put_port vss     metal1 0.00 0.20 0.80 1.00 8
save tile_edge_cell.mag

# ============================================================================
# CELL 2: dummy_load_cell (14.0 x 24.0 um)
# D0 straight (oy=2): p n p n ; D1 swapped (oy=12): n p p n ; vk tied to vss
# Local coupler pins: ip_a y6.875, ip_b y7.60, in_b y8.40, in_a y9.20, vk y1.625
# ============================================================================
cellname create dummy_load_cell
load dummy_load_cell

set dxx 2.5
box values ${dxx}um 2.2um ${dxx}um 2.2um
getcell coupler_gm_1way
identify Dstraight
box values ${dxx}um 12.2um ${dxx}um 12.2um
getcell coupler_gm_1way
identify Dswapped

set dxp 2.75
# VSS-tied M4 shield stubs parallel to uppers (pure self-cap, no p-n cross)
# tied south to VSS rail via stacked vias (p extended for P/N rebalance)
paint_rect metal4 3.55 0.60 3.95 32.00
paint_rect metal4 10.05 0.60 10.45 28.00
put_via3 3.75 0.90
put_via3 10.25 0.90
box values 3.50um 0.65um 4.00um 1.15um
paint metal3
box values 3.50um 0.65um 4.00um 1.15um
paint metal2
box values 10.00um 0.65um 10.50um 1.15um
paint metal3
box values 10.00um 0.65um 10.50um 1.15um
paint metal2
put_via2 3.75 0.90
put_via2 10.25 0.90
put_via1 3.75 0.90
put_via1 10.25 0.90

# M4 west spines: lower pair full-tap span, then jog apart (self kept, mutual cut)
# lower p x=0.8 / n x=1.85 (shifted) to y23; uppers p x=3.0 / n x=11.0 to top
paint_rect metal4 0.60 0.00 1.00 23.00
paint_rect metal4 1.65 0.00 2.05 23.00
paint_rect metal4 2.80 21.74 3.20 44.66
paint_rect metal4 10.80 22.74 11.20 44.66
# M3 jogs (p y21.9, n y22.9) + via3s
paint_rect metal3 0.64 21.74 3.20 22.06
put_via3 0.80 21.90
put_via3 3.00 21.90
paint_rect metal3 1.69 22.74 11.20 23.06
put_via3 1.85 22.90
put_via3 11.00 22.90
# p taps: D0 gate 8.875, D0 drain 10.40, D1 gate 21.20, D1 drain 19.60
tap_to_spine $dxp 8.875 0.80
tap_to_spine $dxp 10.40 0.80
tap_to_spine $dxp 21.20 0.80
tap_to_spine $dxp 19.60 0.80
# n taps: D0 gate 11.20, D0 drain 9.60, D1 gate 18.875, D1 drain 20.40
tap_to_spine $dxp 11.20 1.85
tap_to_spine $dxp 9.60 1.85
tap_to_spine $dxp 18.875 1.85
tap_to_spine $dxp 20.40 1.85

# VSS-tied en-rail replicas (M2, mimic tile en-rail fringe at AC ground)
paint_rect metal2 2.50 4.465 13.20 4.785
paint_rect metal2 2.50 14.465 13.20 14.785
paint_rect metal2 2.50 24.465 13.20 24.785
paint_rect metal2 2.50 34.465 13.20 34.785
put_via1 13.00 4.625
put_via1 13.00 14.625
put_via1 13.00 24.625
put_via1 13.00 34.625

# M2 VSS ground plane under east taps (interlayer plate self-cap, no p-n cross)
# (REMOVED: M2 congested with port stubs - use M1 shield instead, see below)
# M1 VSS shield under west spine pair (cuts lateral mutual, adds self to VSS)
# (merges with VSS rail; clear of coupler M1: west region has no cell shapes)
paint_rect metal1 0.00 0.20 2.20 23.00
# East load stubs (M4): p fed only from D0 (lower), n only from D1 (upper)
# -> zero p/n lateral overlap; stubs staggered with no parallel run
paint_rect metal4 12.20 6.00 12.60 14.00
paint_rect metal4 13.20 17.00 13.60 23.00
# East taps (M3): p lower pair to p-stub, n upper pair to n-stub
foreach y {8.875 10.40} {
    paint_rect metal3 2.91 [expr {$y - 0.16}] 12.56 [expr {$y + 0.16}]
    put_via3 12.40 $y
}
foreach y {18.875 20.40} {
    paint_rect metal3 2.91 [expr {$y - 0.16}] 13.56 [expr {$y + 0.16}]
    put_via3 13.40 $y
}

# Global VSS rail + tie row
paint_rect metal1 0.00 0.20 14.00 1.00
paint_rect psd    0.50 0.35 13.50 0.85
paint_rect li     0.60 0.40 13.40 0.80
for {set tx 1.0} {$tx <= 13.01} {set tx [expr {$tx + 1.0}]} {
    paint_rect psc  [expr {$tx - 0.085}] 0.515 [expr {$tx + 0.085}] 0.685
    box values [expr {$tx - 0.085}]um 0.515um [expr {$tx + 0.085}]um 0.685um
    sky130::mcon_draw horz
}

# VSS vertical + bridges to coupler rails (x=13.0, clear of n-upper for symmetry)
paint_rect metal1 12.885 0.20 13.115 44.00
paint_rect metal1 10.50 2.48 13.115 2.72
paint_rect metal1 10.50 12.48 13.115 12.72

# vk (=vss) straps: M2 from coupler vk rails west, M1 spine down to VSS rail
paint_rect metal2 1.00 3.465 10.50 3.785
paint_rect metal2 1.00 13.465 10.50 13.785
paint_rect metal1 0.885 0.20 1.115 13.80
put_via1 1.00 3.625
put_via1 1.00 13.625

put_port p   metal4 0.60 0.00 1.00 0.60 1
put_port n   metal4 1.50 0.00 2.05 0.60 2
put_port vss metal1 0.00 0.20 0.80 1.00 3
save dummy_load_cell.mag

# ============================================================================
# DRC + extract + GDS per cell
# ============================================================================
load tile_edge_cell
drc style drc(full)
drc check
drc catchup
puts "=== tile_edge_cell DRC ==="
drc count total
select top cell
foreach {why boxes} [drc listall why] {
    puts "  TILE_DRC ([llength $boxes]): $why | sample=[lindex $boxes 0]"
}
extract all
ext2spice lvs
ext2spice hierarchy off
ext2spice subcircuit top on
ext2spice -o tile_edge_cell_lvs.spice
ext2spice hierarchy on
ext2spice -o tile_edge_cell_pex.spice
ext2spice hierarchy off
ext2spice cthresh 0
ext2spice rthresh 0
ext2spice -o tile_edge_cell_flat.spice
gds write tile_edge_cell.gds

load dummy_load_cell
drc style drc(full)
drc check
drc catchup
puts "=== dummy_load_cell DRC ==="
drc count total
select top cell
foreach {why boxes} [drc listall why] {
    puts "  DUMMY_DRC ([llength $boxes]): $why | sample=[lindex $boxes 0]"
}
extract all
ext2spice lvs
ext2spice hierarchy off
ext2spice subcircuit top on
ext2spice -o dummy_load_cell_lvs.spice
ext2spice hierarchy on
ext2spice -o dummy_load_cell_pex.spice
ext2spice hierarchy off
ext2spice cthresh 0
ext2spice rthresh 0
ext2spice -o dummy_load_cell_flat.spice
gds write dummy_load_cell.gds

writeall force
quit -noprompt
