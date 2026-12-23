gds read $env(CLOCK_CELL).gds
load $env(CLOCK_CELL)
select top cell
expand
puts "SIZE [box width] [box height]"
drc style drc(full)
drc euclidean on
drc check
drc catchup
drc count total
foreach {why boxes} [drc listall why] {puts "$why [llength $boxes] [lindex $boxes 0]"}
flatten physical
load physical
extract all
feedback save errors.txt
ext2spice lvs
ext2spice hierarchy off
ext2spice subcircuit top on
ext2spice -o lvs.spice
ext2spice cthresh 0
ext2spice -o pex.spice
quit -noprompt
