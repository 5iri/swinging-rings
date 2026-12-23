# ============================================================================
# ref_trim_bank v2: physical 4-bit switched-MIM bank. Fixes from DRC dbg:
#  - NO via3 on cap stripe (cap has own via3 array; overlap = abut violation).
#    Mid connects via direct met3/met4 overlaps + free-area via3 stub at y7.5.
#  - Top via stacks moved north of device rails (y~7) to avoid rail mcon cuts.
#  - Gate met1 extension ends at 2.3 (0.2 gap to rails).
#  - Track via met2 pads 0.3 (0.2 gap to adjacent track).
#  - Wider met3 verticals (0.46) for via2 enclosure; source spine offset -0.85.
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
proc place_switch {instname cx cy} {
    box values 0um 0um 0um 0um
    magic::gencell sky130::sky130_fd_pr__nfet_01v8 $instname \
        w 4.0 l 0.15 nf 1 m 1 guard 0 topc 0 botc 1 conn_gates 0 \
        full_metal 1 viasrc 100 viadrn 100 viagate 100 doports 0
    select cell $instname
    set bb [box values]
    set x1 [magic::i2u [lindex $bb 0]]
    set y1 [magic::i2u [lindex $bb 1]]
    set x2 [magic::i2u [lindex $bb 2]]
    set y2 [magic::i2u [lindex $bb 3]]
    set cur_cx [expr {($x1 + $x2) / 2.0}]
    set pad 0.13
    set cur_cy [expr {$y2 - (4.0 / 2.0 + $pad)}]
    move e [expr {$cx - $cur_cx}]um
    move n [expr {$cy - $cur_cy}]um
    select clear
}
proc place_cap {instname w l lx by} {
    box values 0um 0um 0um 0um
    magic::gencell sky130::sky130_fd_pr__cap_mim_m3_1 $instname \
        w $w l $l nx 1 ny 1 bconnect 1 tconnect 1 doports 0
    select cell $instname
    set bb [box values]
    set x1 [magic::i2u [lindex $bb 0]]
    set y1 [magic::i2u [lindex $bb 1]]
    move e [expr {$lx - $x1}]um
    move n [expr {$by - $y1}]um
    identify $instname
    select clear
}

cellname create ref_trim_bank
load ref_trim_bank

set CW 70.0
set CAPCY 16.0

# ---- global VSS rail + substrate ties (south) ----
paint_rect metal1 0.00 0.20 $CW 1.00
paint_rect psd    0.50 0.35 69.50 0.85
paint_rect li     0.60 0.40 69.40 0.80
for {set tx 1.0} {$tx <= 69.01} {set tx [expr {$tx + 1.0}]} {
    paint_rect psc [expr {$tx - 0.085}] 0.515 [expr {$tx + 0.085}] 0.685
    box values [expr {$tx - 0.085}]um 0.515um [expr {$tx + 0.085}]um 0.685um
    sky130::mcon_draw horz
}

set caps {
    R0 2 2  6.0 rip 11.0 0
    R1 2 4 12.0 rip 11.0 1
    R2 4 4 20.0 rip 11.0 2
    R3 4 8 30.0 rip 11.0 3
    N0 2 2 38.0 rin 11.0 0
    N1 2 4 44.0 rin 11.0 1
    N2 4 4 52.0 rin 11.0 2
    N3 4 8 62.0 rin 11.0 3
}
foreach {nm w l cx side raily bit} $caps {
    if {$w == 2} { set hwx 2.08 } else { set hwx 3.08 }
    set hhy [expr {$l / 2.0 + 0.2}]
    place_cap Xc_${nm} $w $l [expr {$cx - $hwx}] [expr {$CAPCY - $hhy}]
}

set tracky {2.5 3.0 3.5 4.0}
foreach {nm w l cx side raily bit} $caps {
    if {$w == 2} { set sx [expr {$cx + 1.82}] } else { set sx [expr {$cx + 2.82}] }
    set sw_cx [expr {$sx - 0.22}]
    set sw_cy 4.5
    place_switch Xsw_${nm} $sw_cx $sw_cy

    set jx [expr {$sx + 0.85}]
    set ty [lindex $tracky $bit]
    set srcx [expr {$sx - 0.85}]

    # --- mid net: met3 vertical (0.46) from y7.0 to CAPCY, overlaps bottom plate ---
    paint_rect metal3 [expr {$sx - 0.23}] 7.00 [expr {$sx + 0.23}] $CAPCY
    # met4 island overlapping stripe (NO via3 here: cap owns via3 array)
    paint_rect metal4 [expr {$sx - 0.30}] [expr {$CAPCY - 0.30}] [expr {$sx + 0.30}] [expr {$CAPCY + 0.30}]
    # free-area via3 stub at y7.5 (gives met3/met4 via interaction)
    paint_rect metal4 [expr {$sx - 0.30}] 7.00 [expr {$sx + 0.30}] 8.00
    put_via3 $sx 7.5
    # stacked via1+via2 at (sx,7.0): met1 jumper from drain rail (ends 6.5)
    paint_rect metal1 [expr {$sx - 0.15}] 6.40 [expr {$sx + 0.15}] 7.15
    put_via1 $sx 7.0
    paint_rect metal2 [expr {$sx - 0.25}] 6.75 [expr {$sx + 0.25}] 7.25
    put_via2 $sx 7.0

    # --- source net: jumper + west jog + stack at (srcx,6.9), spine to vss ---
    # NOTE: via procs auto-paint metal (via1->m1/m2, via2->m2/m3); keep jog clear of auto shapes
    paint_rect metal1 [expr {$sx - 0.59}] 6.40 [expr {$sx - 0.35}] 6.90
    paint_rect metal1 [expr {$srcx - 0.25}] 6.75 [expr {$sx - 0.35}] 7.05
    put_via1 $srcx 6.9
    paint_rect metal2 [expr {$srcx - 0.25}] 6.65 [expr {$srcx + 0.25}] 7.15
    put_via2 $srcx 6.9
    paint_rect metal3 [expr {$srcx - 0.25}] 0.60 [expr {$srcx + 0.25}] 7.15
    paint_rect metal2 [expr {$srcx - 0.25}] 0.35 [expr {$srcx + 0.25}] 0.85
    put_via2 $srcx 0.6
    put_via1 $srcx 0.6

    # --- gate net: met1 ext (ends 2.3) + island + via1, met2 jog, via2, met3 vert ---
    paint_rect metal1 [expr {$sw_cx - 0.145}] 1.30 [expr {$sw_cx + 0.145}] 2.30
    paint_rect metal1 [expr {$sw_cx - 0.25}] 1.35 [expr {$sw_cx + 0.25}] 1.85
    put_via1 $sw_cx 1.6
    paint_rect metal2 [expr {$sw_cx - 0.25}] 1.45 [expr {$jx + 0.15}] 1.75
    paint_rect metal3 [expr {$jx - 0.25}] 1.35 [expr {$jx + 0.25}] 1.85
    put_via2 $jx 1.6
    paint_rect metal3 [expr {$jx - 0.23}] 1.60 [expr {$jx + 0.23}] $ty
    paint_rect metal3 [expr {$jx - 0.25}] [expr {$ty - 0.25}] [expr {$jx + 0.25}] [expr {$ty + 0.25}]
    put_via2 $jx $ty

    # --- top terminal: met4 vertical at vx=cx-0.88 from rail_y to CAPCY+1 ---
    set vx [expr {$cx - 0.88}]
    paint_rect metal4 [expr {$vx - 0.20}] $raily [expr {$vx + 0.20}] [expr {$CAPCY + 1.0}]
    if {$side == "rip"} {
        paint_rect metal4 1.80 [expr {$raily - 0.20}] [expr {$vx + 0.20}] [expr {$raily + 0.20}]
    } else {
        paint_rect metal4 [expr {$vx - 0.20}] [expr {$raily - 0.20}] 68.20 [expr {$raily + 0.20}]
    }
}

# ---- rip/rin spines (met4) + floating-fix via3/met3 islands ----
paint_rect metal4 1.80 10.00 2.20 15.00
paint_rect metal3 1.75 10.55 2.25 11.05
put_via3 2.0 10.8
paint_rect metal4 67.80 10.00 68.20 15.00
paint_rect metal3 67.75 10.55 68.25 11.05
put_via3 68.0 10.8

# ---- tk track horizontals (met2) spanning each bit pair ----
# jx: bit0 R0 8.67/N0 40.67 ; bit1 14.67/46.67 ; bit2 23.67/55.67 ; bit3 33.67/65.67
paint_rect metal2  8.30 2.35 41.10 2.65
paint_rect metal2 14.30 2.85 47.10 3.15
paint_rect metal2 23.30 3.35 56.10 3.65
paint_rect metal2 33.30 3.85 66.10 4.15
foreach {jx ty} {8.67 2.5 40.67 2.5 14.67 3.0 46.67 3.0 23.67 3.5 55.67 3.5 33.67 4.0 65.67 4.0} {
    # no extra met2 pad: via2 auto-metal (0.30x0.40) merges with track, keeps 0.15 gap to neighbor track
}

# ---- top-level ports (order: rip rin t0 t1 t2 t3 vss) ----
put_port rip metal4 0.00 10.80 0.80 11.20 1
paint_rect metal4 0.00 10.80 2.20 11.20
put_port rin metal4 69.20 10.80 70.00 11.20 2
paint_rect metal4 67.80 10.80 70.00 11.20
put_port t0 metal2  8.52 2.35  8.82 2.65 3
put_port t1 metal2 14.52 2.85 14.82 3.15 4
put_port t2 metal2 23.52 3.35 23.82 3.65 5
put_port t3 metal2 33.52 3.85 33.82 4.15 6
put_port vss metal1 0.00 0.20 0.80 1.00 7

save ref_trim_bank.mag
drc style drc(full)
drc check
drc catchup
puts "=== ref_trim_bank DRC ==="
drc count total
select top cell
foreach {why boxes} [drc listall why] {
    puts "  TRIM_DRC ([llength $boxes]): $why | sample=[lindex $boxes 0]"
}
extract all
ext2spice lvs
ext2spice hierarchy off
ext2spice subcircuit top on
ext2spice -o out/ref_trim_bank_lvs_extracted.spice
ext2spice hierarchy on
ext2spice cthresh 0
ext2spice rthresh 0
ext2spice -o out/ref_trim_bank_pex.spice
gds write out/ref_trim_bank.gds
quit -noprompt
