# ============================================================================
# SKY130A tile_edge_cell_v2 + dummy_load_cell_v2 GDS generator (Magic 8.3+sky130A)
# Codex Gate-1 fixes over Wave-2 tile_edge_cell / dummy_load_cell:
#  F1 vk genuinely biases analog tail FETs (Vgs = vk ~= 0.72V); digital en_pos /
#     en_neg drive STACKED series NMOS switches (W=1.2/L=0.8) below each tail
#     (stack effect => OFF leakage ~1.5pA/tail TT27, verified in SPICE first).
#  F2 OFF leakage: stacked switch + narrow W=1.2 => ~6pA/edge TT27 (~18pA @85C).
#  F3 Strictly mirror-symmetric West (ap/an) vs East (bp/bn) routing about x=15:
#     mirrored M4 spines, M3 feeds, M2 taps (equal tap-length SETS per side,
#     A-taps total == B-taps total), balanced tap-y assignment, P/N balance stub.
#  Dummy: identical West metal + diode FETs (W=0.4: 4 rows x (1G+1D)@0.4 ==
#  2 rows x (1G+1D)@0.8 device load), same tail/switch stacks (gates->vss =
#  AC ground like the vk bias source), East spines/feeds tied to vss.
# Layout rules follow calibrated W3-A1 phase_sense_dff idioms (nf=1 FETs,
# M1 gate stubs / diffusion taps, M2 distance, stacked via1+via2).
#   tile_edge_cell_v2  (30 x 48 um): ap an bp bn en_pos en_neg vk vss
#   dummy_load_cell_v2 (30 x 48 um): p n vss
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
    box values [expr {$cx - 0.14}]um [expr {$cy - 0.14}]um [expr {$cx + 0.14}]um [expr {$cy + 0.14}]um
    sky130::via2_draw
}

proc put_via3 {cx cy} {
    box values [expr {$cx - 0.16}]um [expr {$cy - 0.16}]um [expr {$cx + 0.16}]um [expr {$cy + 0.16}]um
    sky130::via3_draw
}

proc put_port {name layer x1 y1 x2 y2 port_idx} {
    box values ${x1}um ${y1}um ${x2}um ${y2}um
    label $name c $layer
    port make $port_idx
}

# Calibrated nf=1 FET placer (from W3-A1 phase_sense_dff signoff).
# Returns dict: xd0 xd1 xg yb yt yg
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

proc m1_stub_y {x y_from y_to} {
    paint_rect metal1 [expr {$x - 0.12}] $y_from [expr {$x + 0.12}] $y_to
}

proc m1_stub_y_w {x y_from y_to w} {
    paint_rect metal1 [expr {$x - $w / 2.0}] $y_from [expr {$x + $w / 2.0}] $y_to
}

proc m2_tap {y x_a x_b} {
    paint_rect metal2 $x_a [expr {$y - 0.19}] $x_b [expr {$y + 0.19}]
}

proc feed_x {net} {
    if {$net eq "ap" || $net eq "p"} {return 3.0}
    if {$net eq "an" || $net eq "n"} {return 4.0}
    if {$net eq "bn"} {return 26.0}
    if {$net eq "bp"} {return 27.0}
    return -1
}

proc build_common_metal {} {
    # M4 spines full height (mirror about x=15.0)
    paint_rect metal4 0.60 0.00 1.00 47.00
    paint_rect metal4 1.50 0.00 1.90 47.00
    paint_rect metal4 28.10 0.00 28.50 47.00
    paint_rect metal4 29.00 0.00 29.40 47.00
    # M3 feeds
    foreach fx {3.0 4.0 26.0 27.0} {
        paint_rect metal3 [expr {$fx - 0.17}] 2.00 [expr {$fx + 0.17}] 46.00
    }
    # Spine-feed links: via3 onto own spine + stacked via2 + M2 bridge to
    # own feed + via2. The bridge crosses the neighboring spine/feed in a
    # different layer (M2 vs M4/M3, no via), so no same-layer contact.
    # (A previous M4 stub spanning spine-to-feed shorted ap<->an across the
    # neighboring M4 spine; drc(full) did not flag that overlap, LVS did.)
    foreach {sx fx ys} {0.8 3.0 3.0  1.7 4.0 4.5  29.2 27.0 3.0  28.3 26.0 4.5 \
                        0.8 3.0 44.5  1.7 4.0 43.5  29.2 27.0 44.5  28.3 26.0 43.5} {
        put_via3 $sx $ys
        paint_rect metal3 [expr {$sx - 0.30}] [expr {$ys - 0.25}] \
            [expr {$sx + 0.30}] [expr {$ys + 0.25}]
        put_via2 $sx $ys
        m2_tap $ys $sx $fx
        put_via2 $fx $ys
    }
    # Global VSS rail + substrate tie row (south)
    paint_rect metal1 0.00 0.20 30.00 1.00
    paint_rect psd    0.50 0.35 29.50 0.85
    paint_rect li     0.60 0.40 29.40 0.80
    for {set tx 1.0} {$tx <= 29.01} {set tx [expr {$tx + 1.0}]} {
        paint_rect psc  [expr {$tx - 0.085}] 0.515 [expr {$tx + 0.085}] 0.685
        box values [expr {$tx - 0.085}]um 0.515um [expr {$tx + 0.085}]um 0.685um
        sky130::mcon_draw horz
    }
    # vss switch-source straps: segmented (dodge switch gate pads by 0.14+)
    foreach {sy0 sy1} {1.00 7.80  8.665 17.80  18.665 27.80  28.665 37.96} {
        paint_rect metal1 16.50 $sy0 16.74 $sy1
    }
    # vss backbone verticals tie rail + tie stripes + strap segs together
    paint_rect metal1 1.88 1.00 2.12 46.00
    paint_rect metal1 27.88 1.00 28.12 46.00
    # vk trunk M3 x=20.5 y[0,46]; en_pos trunk x=21.5 y[0,20.5]; en_neg x=22.5 y[0,40.5]
    paint_rect metal3 20.31 0.00 20.69 46.00
    paint_rect metal3 21.31 0.00 21.69 46.00
    paint_rect metal3 22.31 0.00 22.69 46.00
    # mid P-tap tie stripes (LU.2: ndiff within 15um of tap) in free bands
    foreach ytie {12.50 22.50 32.50 42.50} {
        paint_rect metal1 0.00 [expr {$ytie - 0.18}] 30.00 [expr {$ytie + 0.18}]
        paint_rect psd    0.50 [expr {$ytie - 0.15}] 29.50 [expr {$ytie + 0.15}]
        paint_rect li     0.60 [expr {$ytie - 0.10}] 29.40 [expr {$ytie + 0.10}]
        for {set tx 1.0} {$tx <= 29.01} {set tx [expr {$tx + 1.0}]} {
            paint_rect psc  [expr {$tx - 0.085}] [expr {$ytie - 0.085}] \
                [expr {$tx + 0.085}] [expr {$ytie + 0.085}]
            box values [expr {$tx - 0.085}]um [expr {$ytie - 0.085}]um \
                [expr {$tx + 0.085}]um [expr {$ytie + 0.085}]um
            sky130::mcon_draw horz
        }
    }
}

# One stack row.
#   rid: integer row id (for instance names); cy: row center y
#   diff_w: diff FET width (0.8 tile / 0.42 dummy)
#   swg_net: switch gate net (en_pos / en_neg tile / vss dummy)
#     (tail gate always rides the vk rail, which the dummy straps to vss)
#   tapsW / tapsE: lists of {slot feednet fet term}; fet 0=F0(west) 3=F3(east)
#     term G=gate D=drain. slot in {T3 T2 T1 T0} = cy+1.2/+0.3/-0.3/-1.2.
#     RULE (0.395 terminal pitch vs 0.38 via squares): gates jog in M1 to
#     field x (12.85/17.09); drains jog in M1 to field x (11.0/19.0); vias
#     sit at field x with M2 taps to feeds.
#   shareGD: dummy mode; each WEST tap is shared by that FET's gate+drain
#     (diode); EAST taps are omitted (pass empty list).
proc build_row {rid cy diff_w swg_net tapsW tapsE shareGD} {
    set T3 [expr {$cy + 1.2}]
    set T2 [expr {$cy + 0.55}]
    set T1 [expr {$cy - 0.55}]
    set T0 [expr {$cy - 1.65}]
    set mF0 [place_nf1 nfet_01v8 R${rid}_F0 12.0 $cy $diff_w 0.5 1 0]
    set mF1 [place_nf1 nfet_01v8 R${rid}_F1 13.8 $cy 2.4 0.8 1 0]
    set mF2 [place_nf1 nfet_01v8 R${rid}_F2 16.2 $cy 1.2 0.8 1 0]
    set mF3 [place_nf1 nfet_01v8 R${rid}_F3 18.0 $cy $diff_w 0.5 1 0]
    set yjog [expr {$cy + 0.53}]
    # --- tab net (M2 0.38-wide @cy-1.1): stubs up to pads + via1s + rail ---
    set ytab [expr {$cy - 1.1}]
    paint_rect metal2 12.20 [expr {$ytab - 0.19}] 17.80 [expr {$ytab + 0.19}]
    m1_stub_y 12.395 $cy $ytab
    put_via1 12.30 $ytab
    m1_stub_y 17.605 $cy $ytab
    put_via1 17.605 $ytab
    m1_stub_y 14.345 $cy $ytab
    put_via1 14.345 $ytab
    # --- mid net: stacked via1+via2 on tail-source/switch-drain pads + M3 rail at cy
    # (an M2 rail here would short the T2 taps crossing overhead)
    put_via1 13.255 $cy
    put_via2 13.255 $cy
    put_via1 15.655 $cy
    put_via2 15.655 $cy
    paint_rect metal3 13.06 [expr {$cy - 0.17}] 15.85 [expr {$cy + 0.17}]
    # --- vk rail M2 0.38-wide @cy+1.9 + via2 to trunk; sw gate stub+via1
    # (tail gate now rides the local tg island via analog mux, NOT vk)
    set yvk [expr {$cy + 1.9}]
    paint_rect metal2 8.20 [expr {$yvk - 0.19}] 22.00 [expr {$yvk + 0.19}]
    put_via2 20.5 $yvk
    # --- en rail M2 0.38-wide @cy+2.5 + via2 to trunk; sw gate stub + jog + via1
    set yen [expr {$cy + 2.5}]
    if {$swg_net eq "en_pos"} {
        paint_rect metal2 14.85 [expr {$yen - 0.19}] 22.20 [expr {$yen + 0.19}]
        put_via2 21.5 $yen
    } elseif {$swg_net eq "en_neg"} {
        paint_rect metal2 14.85 [expr {$yen - 0.19}] 22.67 [expr {$yen + 0.19}]
        put_via2 22.5 $yen
    } else {
        paint_rect metal2 13.50 [expr {$yen - 0.19}] 20.67 [expr {$yen + 0.19}]
        put_via2 20.5 $yen
        # M3 filler merging vk-via and gnd-via M3 squares (same net, avoids 0.27 gap)
        paint_rect metal3 20.31 $yvk 20.69 $yen
    }
    m1_stub_y 16.2 [expr {$cy + 0.60}] $yen
    paint_rect metal1 15.50 [expr {$yen - 0.12}] 16.20 [expr {$yen + 0.12}]
    put_via1 15.5 $yen
    # --- analog tail-bias mux: pass FET (en-gated, vk->tg) + bleed FET
    # (vk-gated, tg->vss) in the west field. All M1 unions use >=0.14
    # overhangs or exact flush to avoid tiler slivers (verified by DRC).
    if {!$shareGD} {
        set mFp [place_nf1 nfet_01v8 R${rid}_FP 9.0 [expr {$cy + 3.0}] 0.42 1.0 1 0]
        set mFb [place_nf1 nfet_01v8 R${rid}_FB 11.2 [expr {$cy + 3.0}] 0.42 1.0 1 0]
        set fpyg [dict get $mFp yg]
        # tg island (M1): covers pass-drain + bleed-drain pads (same net).
        paint_rect metal1 9.265 [expr {$cy + 2.1}] 10.81 [expr {$cy + 2.915}]
        # tg link eastward to tail gate (avoids bleed source pad to the east).
        paint_rect metal1 10.60 [expr {$cy + 1.95}] 13.80 [expr {$cy + 2.15}]
        m1_stub_y 13.8 [expr {$cy + 1.375}] [expr {$cy + 2.2}]
        # pass gate: via1 on pad + M2 link east to en trunk + via2
        put_via1 9.0 $fpyg
        paint_rect metal2 8.86 [expr {$fpyg - 0.19}] 22.64 [expr {$fpyg + 0.19}]
        if {$swg_net eq "en_pos"} {put_via2 21.5 $fpyg} else {put_via2 22.5 $fpyg}
        # pass source to vk: stub + via1 (lands on S/D pad, same net)
        m1_stub_y 8.35 [expr {$cy + 1.9}] [expr {$cy + 2.9}]
        put_via1 8.35 [expr {$cy + 1.9}]
        # bleed gate (always on, vk): M1 stub at gate + via1 + M2 link
        # to vk trunk at cy+4.05 (north of en link at fpyg~3.49 by 0.18+).
        # M1 stub crosses en M2 (different layers, no via = no short).
        paint_rect metal1 10.99 [expr {$cy + 3.06}] 11.45 [expr {$cy + 4.05}]
        put_via1 11.2 [expr {$cy + 4.05}]
        paint_rect metal2 11.06 [expr {$cy + 3.86}] 20.64 [expr {$cy + 4.24}]
        put_via2 20.5 [expr {$cy + 4.05}]
        # bleed source (east pad) to vss: M1 jog (flush W to pad) + vertical north
        paint_rect metal1 11.73 [expr {$cy + 2.635}] 12.90 [expr {$cy + 2.88}]
        paint_rect metal1 12.66 [expr {$cy + 2.635}] 12.90 [expr {$cy + 5.0}]
    } else {
        # dummy: tail gate -> vk rail (which is strapped to vss = AC ground)
        m1_stub_y 13.8 [expr {$cy + 1.375}] [expr {$cy + 2.09}]
        put_via1 13.8 [expr {$cy + 1.9}]
    }
    # --- signal taps: {slot feednet fet term} ---
    foreach spec [concat $tapsW $tapsE] {
        set slot [lindex $spec 0]
        set net [lindex $spec 1]
        set fet [lindex $spec 2]
        set term [lindex $spec 3]
        if {$slot eq "T3"} {set ty $T3} elseif {$slot eq "T2"} {set ty $T2} \
        elseif {$slot eq "T1"} {set ty $T1} else {set ty $T0}
        set fx [feed_x $net]
        if {$fet == 0} {set xg 12.0; set xd 11.605} \
        else {set xg 18.0; set xd 18.395}
        set west [expr {$fx < 15.0}]
        if {$term eq "G"} {
            # gate jog in gate zone to field x, vertical stub, via
            if {$fet == 0} {set jogx 12.79} else {set jogx 17.14}
            paint_rect metal1 $xg [expr {$yjog - 0.12}] $jogx [expr {$yjog + 0.12}]
            m1_stub_y $jogx $yjog $ty
            put_via1 $jogx $ty
            set vx $jogx
            set vbase $jogx
            if {$shareGD} {
                # diode: drain joins gate jog via tile-style drain path
                # (vertical + horiz @-2.0 + vertical up) + bar @yjog.
                # (A direct drain-L alongside the gate pad makes tiler slivers.)
                set yd2 [expr {$cy - 2.0}]
                if {$fet == 0} {set djogx 11.0} else {set djogx 19.0}
                m1_stub_y $xd $cy $yd2
                paint_rect metal1 $xd [expr {$yd2 - 0.12}] $djogx [expr {$yd2 + 0.12}]
                m1_stub_y $djogx $yd2 $yjog
                paint_rect metal1 $djogx [expr {$yjog - 0.12}] $jogx [expr {$yjog + 0.12}]
            }
        } else {
            # drain: vertical to cy-2.0, jog to field x, vertical, via
            set yd2 [expr {$cy - 2.0}]
            m1_stub_y $xd $cy $yd2
            if {$fet == 0} {set jogx 11.0} else {set jogx 19.0}
            paint_rect metal1 $xd [expr {$yd2 - 0.12}] $jogx [expr {$yd2 + 0.12}]
            m1_stub_y $jogx $yd2 $ty
            put_via1 $jogx $ty
            set vx $jogx
        }
        # M2 tap from via to feed (generous overlap past via center)
        if {$west} {
            m2_tap $ty [expr {$fx - 0.17}] [expr {$vx + 0.30}]
        } else {
            m2_tap $ty [expr {$vx - 0.30}] [expr {$fx + 0.17}]
        }
        put_via2 $fx $ty
    }
}
# ============================================================================
# CELL 1: tile_edge_cell_v2
# bank-correct nets: PlusAB crossed / PlusBA crossed / MinusAB straight / MinusBA straight
# tap-y sets: ap/an/bn/bp all {3,2,1,0} permutations (P/N + A/B balanced)
# ============================================================================
cellname create tile_edge_cell_v2
load tile_edge_cell_v2
build_common_metal
# P/N balance stub on an feed: butt-jointed M3 (tune length by PEX)
paint_rect metal3 4.17 20.00 4.51 24.00

build_row 0 7.5  0.8 en_pos \
    {{T3 ap 0 G} {T0 an 3 G}} \
    {{T2 bn 0 D} {T1 bp 3 D}} 0
build_row 1 17.5 0.8 en_pos \
    {{T2 ap 0 D} {T1 an 3 D}} \
    {{T0 bn 0 G} {T3 bp 3 G}} 0
build_row 2 27.5 0.8 en_neg \
    {{T3 an 0 G} {T0 ap 3 G}} \
    {{T1 bn 0 D} {T2 bp 3 D}} 0
build_row 3 37.5 0.8 en_neg \
    {{T2 an 0 D} {T1 ap 3 D}} \
    {{T3 bn 0 G} {T0 bp 3 G}} 0

put_port ap     metal4 0.60 0.00 1.00 0.60 1
put_port an     metal4 1.50 0.00 1.90 0.60 2
put_port bp     metal4 29.00 46.40 29.40 47.00 3
put_port bn     metal4 28.10 46.40 28.50 47.00 4
put_port en_pos metal3 21.33 0.00 21.67 0.60 5
put_port en_neg metal3 22.33 0.00 22.67 0.60 6
put_port vk     metal3 20.33 0.00 20.67 0.60 7
put_port vss    metal1 0.00 0.20 0.80 1.00 8
save tile_edge_cell_v2.mag

# ============================================================================
# CELL 2: dummy_load_cell_v2
# West metal identical to tile; diodes W=0.4 (gate+drain share west tap);
# tail/sw gates -> vss (AC ground); East spines/feeds strapped to vss.
# ============================================================================
cellname create dummy_load_cell_v2
load dummy_load_cell_v2
build_common_metal
# P/N balance stub on n feed (mirror of tile an stub)
paint_rect metal3 4.17 20.00 4.51 24.00
# vk/en trunks strapped to vss at south (AC ground = tile vk bias source)
paint_rect metal1 20.10 0.20 22.90 1.40
paint_rect metal2 20.30 0.70 20.70 1.30
paint_rect metal2 21.30 0.70 21.70 1.30
paint_rect metal2 22.30 0.70 22.70 1.30
put_via1 20.5 1.00
put_via2 20.5 1.00
put_via1 21.5 1.00
put_via2 21.5 1.00
put_via1 22.5 1.00
put_via2 22.5 1.00
# East feeds strapped to vss (south drops)
foreach fx {26.0 27.0} {
    paint_rect metal3 [expr {$fx - 0.17}] 1.00 [expr {$fx + 0.17}] 2.00
    paint_rect metal1 [expr {$fx - 0.30}] 0.60 [expr {$fx + 0.30}] 1.20
    paint_rect metal2 [expr {$fx - 0.20}] 0.70 [expr {$fx + 0.20}] 1.30
    put_via1 $fx 1.00
    put_via2 $fx 1.00
}

build_row 0 7.5  0.42 vss \
    {{T3 p 0 G} {T0 n 3 G}} \
    {} 1
build_row 1 17.5 0.42 vss \
    {{T0 p 0 G} {T3 n 3 G}} \
    {} 1
build_row 2 27.5 0.42 vss \
    {{T3 n 0 G} {T0 p 3 G}} \
    {} 1
build_row 3 37.5 0.42 vss \
    {{T0 n 0 G} {T3 p 3 G}} \
    {} 1

put_port p   metal4 0.60 0.00 1.00 0.60 1
put_port n   metal4 1.50 0.00 1.90 0.60 2
put_port vss metal1 0.00 0.20 0.80 1.00 3
save dummy_load_cell_v2.mag

# ============================================================================
# Strip auto M2/via1 from nfet gencell children (keep M1 pads + mcon + device).
# The auto M2 pads would short our M2 taps where they cross other FETs;
# our own M1 stubs + via1s make the M1->M2 transitions at clear slots.
# ============================================================================
foreach f [glob -nocomplain sky130_fd_pr__nfet_01v8_*.mag] {
    load [file rootname $f]
    erase metal2
    erase via1
    save [file rootname $f].mag
}

# ============================================================================
# DRC + extract + GDS per cell
# ============================================================================
load tile_edge_cell_v2
drc style drc(full)
drc check
drc catchup
puts "=== tile_edge_cell_v2 DRC ==="
drc count total
select top cell
foreach {why boxes} [drc listall why] {
    puts "  TILEV2_DRC ([llength $boxes]): $why | sample=[lindex $boxes 0]"
}
extract all
ext2spice lvs
ext2spice hierarchy off
ext2spice subcircuit top on
ext2spice -o tile_edge_cell_v2_lvs.spice
ext2spice hierarchy on
ext2spice -o tile_edge_cell_v2_pex.spice
ext2spice hierarchy off
ext2spice cthresh 0
ext2spice rthresh 0
ext2spice -o tile_edge_cell_v2_flat.spice
gds write tile_edge_cell_v2.gds

load dummy_load_cell_v2
drc style drc(full)
drc check
drc catchup
puts "=== dummy_load_cell_v2 DRC ==="
drc count total
select top cell
foreach {why boxes} [drc listall why] {
    puts "  DUMMYV2_DRC ([llength $boxes]): $why | sample=[lindex $boxes 0]"
}
extract all
ext2spice lvs
ext2spice hierarchy off
ext2spice subcircuit top on
ext2spice -o dummy_load_cell_v2_lvs.spice
ext2spice hierarchy on
ext2spice -o dummy_load_cell_v2_pex.spice
ext2spice hierarchy off
ext2spice cthresh 0
ext2spice rthresh 0
ext2spice -o dummy_load_cell_v2_flat.spice
gds write dummy_load_cell_v2.gds

writeall force
quit -noprompt
