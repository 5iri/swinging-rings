# Build both test layouts from the same SKY130 ring. Work in a fresh directory.
crashbackups stop
units internal
snap internal
gds read diff_ring_osc4_core.gds

source [file join [file dirname [info script]] .. sky130.tcl]
proc join2 {x y track} {
    wire metal1 .14 $x $y $x $track
    via $x $track
}
proc bus {track args} {
    set xs {}
    foreach {x y} $args {join2 $x $y $track; lappend xs $x}
    wire metal2 .22 [tcl::mathfunc::min {*}$xs] $track [tcl::mathfunc::max {*}$xs] $track
}
proc fet {t x y w l} {
    set lower [expr {$y-$w/2.}]
    set upper [expr {$y+$w/2.}]
    pad ${t}diff $x $y 1.46 $w
    foreach dx {-.55 .55} {contact ${t}diffc [expr {$x+$dx}] $y}
    set g [expr {$t=="p" ? $lower-.35 : $upper+.35}]
    rect poly [expr {$x-$l/2.}] [expr {min($lower-.15,$g)}] [expr {$x+$l/2.}] [expr {max($upper+.15,$g)}]
    pad poly $x $g .33
    contact polycont $x $g
    return $g
}
proc inverter {x {len .15}} {
    set n [fet n $x 22 .42 $len]
    set p [fet p $x 25 .84 .15]
    wire metal1 .18 $x $n $x $p
    set d [expr {$x+.55}]
    wire metal1 .18 $d 22 $d 25
    join2 [expr {$x-.55}] 22 20.05
    join2 [expr {$x-.55}] 25 26.55
}
# Fold long resistors into straight segments with alternating end connections.
proc strip {name x l n {kind xhigh}} {
    set low 17.8
    set high [expr {$low+$l+2}]
    for {set j 0} {$j<$n} {incr j} {
        set u [expr {$x+$j*1.1}]
        at [expr {$u-.175}] [expr {$low-1.08}]
        magic::gencell sky130::sky130_fd_pr__res_${kind}_po_0p35 $name$j \
          w .35 l $l m 1 nx 1 guard 0 snake 0 full_metal 1 vias 1 doports 0
        select clear
        if {$j>0} {
            set y [expr {$j%2 ? $high : $low}]
            wire metal1 .22 [expr {$u-1.1}] $y $u $y
        }
    }
    return $high
}
proc cap {name x y w} {
    at $x $y
    magic::gencell sky130::sky130_fd_pr__cap_mim_m3_1 $name \
       w $w l $w nx 1 ny 1 bconnect 1 tconnect 1 doports 0
    select clear
}
proc plate {x y row} {
    pad metal3 $x $y .5
    via $x $y 4
    wire metal1 .2 $x $y $x $row
}

# The two switches share one short piece of diffusion on each side.
cellname create sampler
load sampler
rect nwell -1.6 1 1.6 3.9
foreach {y width diff cut} {0 .42 ndiff ndiffc 1.9 .84 pdiff pdiffc} {
    pad $diff 0 $y 1.89 $width
    foreach x {-.78 0 .78} {contact $cut $x $y}
    foreach x {-.39 .39} {
        set g [expr {$y + ($x > 0 ? 1 : -1) * ($width/2+.35)}]
        rect poly [expr {$x-.075}] [expr {min($y-$width/2-.15,$g)}] [expr {$x+.075}] [expr {max($y+$width/2+.15,$g)}]
        pad poly $x $g .33
        contact polycont $x $g
        pad metal2 $x $g .30
        box values [expr {$x-.13}]um [expr {$g-.13}]um [expr {$x+.13}]um [expr {$g+.13}]um
        sky130::via1_draw
    }
}
foreach {x net idx} {-.78 ramp 1 0 sample 2 .78 vb 3} {
    rect metal1 [expr {$x-.07}] 0 [expr {$x+.07}] 1.9
    pin $net $idx metal1 $x 1
}
rect metal2 .24 .56 .54 .95
rect metal2 -.54 .75 .54 .95
rect metal2 -.54 .75 -.24 1.13
rect metal2 -1.24 -.66 -.39 -.46
rect metal2 -1.24 -.66 -1.04 2.72
rect metal2 -1.24 2.52 .39 2.72
pin track 4 metal2 -1.14 1
pin send 5 metal2 0 .85
foreach {layer cut y net idx} {nsd nsc 3.25 vdd 6 psd psc -1.145 vss 7} {
    pad $layer 0 $y .45
    contact $cut 0 $y
    pin $net $idx metal1 0 $y
}

# Identical oscillator, input inverter, output receiver and supply routes.
proc start_cell {name east rail ptaps ntaps} {
    cellname create $name
    load $name
    at 0 0
    getcell diff_ring_osc4_core
    select clear
    rect nwell 8 23.4 $east 27.2
    inverter 11.75 .75
    inverter 17
    foreach x $ptaps {
        pad nsd $x 26.55 .5
        contact nsc $x 26.55
        via $x 26.55
    }
    foreach x $ntaps {
        pad psd $x 20.05 .5
        contact psc $x 20.05
        via $x 20.05
    }
    wire metal2 .44 -1.1 20.05 $rail 20.05
    wire metal2 .44 8.5 26.55 48.7 26.55
    wire metal1 .45 47.4 15.3 48.7 15.3
    wire metal1 .45 48.7 15.3 48.7 26.55
    via 48.7 26.55
    wire metal1 .45 -1.1 .6 .5 .6
    wire metal1 .45 -1.1 .6 -1.1 20.05
    via -1.1 20.05
    wire metal2 .22 -1.1 2.425 .4 2.425
    via -1.1 2.425
    wire metal4 .36 11.75 13.5 11.75 16.1
    via 11.75 16.1 4
    pad metal3 11.75 16.1 .5
    wire metal1 .18 11.75 16.1 11.75 22.56
    wire metal2 .22 -1.95 16.7 -1.95 1.625
    wire metal2 .22 -1.95 1.625 .4 1.625
    join2 17 22.56 18.55
    wire metal2 .22 0 18.55 17 18.55
    join2 12.3 22 21.05
    wire metal2 .22 0 21.05 12.3 21.05
    pin tick 1 metal2 .1 18.55
    pin q 2 metal2 .1 21.05
    pin vdd 4 metal1 48.7 22
    pin vss 5 metal1 -1.1 12
}

start_cell fixed_cell 18.5 18 {11.2 16.45} {3 11.2 16.45}
# One-way coupling to the same ring and readout.
fet n 5.2 22 .8 .5
fet n 7.4 22 .8 .5
fet n 6.3 24.5 1.2 .8
wire metal1 .22 5.75 22 6.85 22
wire metal1 .22 6.85 22 6.85 24.5
wire metal1 .22 5.75 24.5 3 24.5
join2 3 24.5 20.05
join2 6.3 25.45 26.55
wire metal2 .22 0 26.55 6.3 26.55
wire metal2 .22 7.95 16.1 11.75 16.1
join2 7.95 22 16.1
wire metal3 .36 .77 12.6 .77 17.3
via .77 17.3 3 2
wire metal2 .22 .77 17.3 4.65 17.3
join2 4.65 22 17.3
wire metal2 .22 -1.95 16.7 3.15 16.7
join2 7.4 22.75 18.55
bus 19.25 5.2 22.75 17.55 22
pin vk 3 metal2 .1 26.55
pin vb 6 metal2 3 16.7
select top cell
expand
gds write fixed_cell.gds

start_cell speed_cell 23.1 33 {8.95 15.55 21.45} {8.95 16.45 21.45 28.85}
at 24.4 20.33
getcell sampler
select clear
foreach x {9.5 19.5 22} {inverter $x}
# Two series pFETs in a common diffusion strip.
fet p 13.9 25 .42 .15
fet p 15 25 .42 .15
join2 15.55 25 26.55
# Reset switch and diode.
fet n 30.2 22 3 .15
foreach y {21.25 23.07 24.89 26.71} {
    fet n 32 $y 0.84 0.17
}
wire metal1 .2 32 22.02 32 27.48
wire metal1 .2 32 27.48 31.45 27.48
wire metal1 .2 31.45 27.48 31.45 21.1
join2 32.55 26.71 20.05
join2 26 20.555 20.05
join2 26 24.95 26.55
wire metal3 .36 12.85 11.4 14.47 11.4
via 12.85 11.4 3 2
wire metal2 .22 12.85 11.4 12.85 16.1
wire metal2 .22 12.85 16.1 13.35 16.1
join2 13.35 25 16.1
# Local logic.
join2 9.5 22.56 21.05
join2 22.55 22 22.7
wire metal2 .20 22.55 22.7 24.86 22.7
wire metal2 .20 26 22.55 28.15 22.55
via 28.15 22.55
bus 17.9 13.9 24.44 20.05 22 22 22.56 28.15 22.55
bus 19.25 15 24.44 17.55 22
join2 30.2 23.85 18.55
wire metal2 .22 30.2 18.55 48 18.55
bus 21.1 30.75 22 31.45 22
bus 16.7 26.78 22.7 41.8 17.8
wire metal2 .22 -1.95 16.7 26.78 16.7

set ro [strip Xro 34.1 14 3]
set ri [strip Xri 37.4 13.5 3]
set lead [strip Xlead 41.8 16 1]
# The 0.35 µm strip needs a 1.27 µm minimum implant even on its own.
# Extend its mask west, from x=41.425 to 40.880. Coordinates use 5 nm units.
property MASKHINTS_URPM "8176 3304 8435 7416"
set start [strip Xstart 42.95 16 5 high]
bus 17.3 10.05 25 34.1 17.8
join2 37.4 17.8 19.25
wire metal2 .22 17.55 19.25 37.4 19.25
join2 42.95 17.8 18.55
bus 27.45 25.22 22.7 36.3 $ro
bus 28.25 19.5 24.23 39.6 $ri
bus 29.05 29.65 22 41.8 $lead
bus 29.85 31.45 23.85 47.35 $start
# MIM capacitor top plates on metal 4, common grounded shield on metal 3.
cap Cstore .5 18.7 28
cap Co 33.8 44.6 2
cap Ci 39.1 44.6 2
wire metal3 .52 30 45.8 41 45.8
wire metal3 .5 -.15 20.05 1.4 20.05
via -.15 20.05 3 2
plate 29.65 48.6 29.05
wire metal4 .4 28 46.25 28 48.6
wire metal4 .4 28 48.6 29.65 48.6
plate 36.3 42.65 $ro
wire metal4 .4 35.1 45.5 35.1 42.65
wire metal4 .4 35.1 42.65 36.3 42.65
plate 39.6 42.65 $ri
wire metal4 .4 39.6 42.65 39.6 45.5

pin rst 3 metal2 47.9 18.55
pin vb 6 metal2 3 16.7
pin hold 7 metal1 29.65 22
select top cell
expand
gds write speed_cell.gds
quit -noprompt
