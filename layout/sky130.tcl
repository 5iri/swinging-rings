# Rectangles, wires and contacts in micrometres
proc at {x y} {box values ${x}um ${y}um ${x}um ${y}um}
proc rect {mat a b c d} {
    box values ${a}um ${b}um ${c}um ${d}um
    paint $mat
}
proc pad {mat x y w {h 0}} {
    if {!$h} {set h $w}
    rect $mat [expr {$x-$w/2.}] [expr {$y-$h/2.}] [expr {$x+$w/2.}] [expr {$y+$h/2.}]
}
proc wire {mat w x1 y1 x2 y2} {
    if {$x1!=$x2 && $y1!=$y2} {error "diagonal $mat"}
    rect $mat [expr {min($x1,$x2)-$w/2.}] [expr {min($y1,$y2)-$w/2.}] [expr {max($x1,$x2)+$w/2.}] [expr {max($y1,$y2)+$w/2.}]
}
proc contact {cut x y} {
    pad locali $x $y .33 .20
    pad $cut $x $y .17
    pad metal1 $x $y .30
    box values [expr {$x-.085}]um [expr {$y-.085}]um [expr {$x+.085}]um [expr {$y+.085}]um
    sky130::mcon_draw horz
}
proc via {x y {top 2} {base 1}} {
    for {set i $base} {$i<$top} {incr i} {
        set w [lindex {0 .32 .42 .46} $i]
        pad metal$i $x $y $w
        pad metal[expr {$i+1}] $x $y $w
        set a [expr {$i==3 ? .17 : .14}]
        box values [expr {$x-$a}]um [expr {$y-$a}]um [expr {$x+$a}]um [expr {$y+$a}]um
        sky130::via${i}_draw
    }
}
proc pin {net id m x y} {
    at $x $y
    box grow c .06um
    label $net c $m
    port make $id
}
