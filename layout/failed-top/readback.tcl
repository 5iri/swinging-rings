gds read kuramoto_chip4x4_top.gds
load kuramoto_chip4x4_top
select top cell
expand
drc style drc(full)
drc check
drc catchup
drc count total
extract all
ext2spice lvs
ext2spice subcircuit top on
ext2spice -o hier.spice
flatten auditflat
load auditflat
extract all
ext2spice lvs
ext2spice hierarchy off
ext2spice subcircuit top on
ext2spice -o flat.spice
quit -noprompt
