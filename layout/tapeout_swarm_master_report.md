# Which layouts can we use?

**Keep both 4 × 4 designs off the fabrication list.** Smaller drawings match their schematics. We have no measurements from manufactured chips.

## What passed on December 13, 2026?

I reopened each of the 30 GDS files directly under `layout/` in a fresh copy of Magic. For each drawing I compared the transistors and wiring with its schematic twice, first keeping the blocks intact and then removing the boundaries.

| Drawing | Geometry violations | Wiring matches |
|---|---:|---:|
| 29 smaller designs | 0 | 58 of 58 |
| [Early 4 × 4](kuramoto_tile4x4_core_wip.gds) | 1,052 | 0 of 2 |
| [Later chip in a separate folder](failed-top/README.md) | 0 | 0 of 2 |

The early design connects both sides of ring 15 together. Magic printed 29 warnings about shorted ports. Removing block boundaries left 545 separate nets where the schematic called for 575. A net is a set of points joined by wire. The later chip passed the geometry rules while connecting the two grounds. [Its input pins also cannot write the requested patterns.](failed-top/README.md)

The December 7 table covered 15 drawings. Three files have changed since those fingerprints were recorded, `mim_delay_cell`, `mim_ring_osc4` and `ps_det2f`. All three passed the new comparisons. The old `tile_edge_cell` leaves the `vk` pin disconnected in both drawing and reference.

## Does a match mean it computes?

1. **XOR.** [Four separate schematic copies](../visuals/README.md) that each held one input pair got all four signs right. The [core drawing](kuramoto_xor_core.gds) has **1,026 physical fingers**. The wiring check combines parallel fingers and counts **404 transistors**. Tests on one core with four successive inputs depended on the operating point and on which wiring effects the simulation included.

   | Simulation at 27 °C | Correct signs | Passed the full signal test |
   |---|---:|---:|
   | Default 0.72 V biases, three drive settings, both orders, device connections only | 3/24 | 0/24 |
   | Default biases, extra drive off, both orders, including wiring capacitance | 3/8 | 0/8 |
   | [Knob-5](gds_core_verification.md), including wiring capacitance, forward | 4/4 | 2/4 |
   | Same setting, reverse | 4/4 | 3/4 |

   The last three rows use the same wiring and no extra drive. Knob-5 changed both the input driver and the biases. It used a direct driver, 0.85 V for the array and reference and 0.68 V for coupling. It passed no strict cases in the forward runs at −40 °C or 85 °C.

   The strict test requires a swing of at least 0.1 V² and a correlation of at least 0.85 in the expected direction. On a fresh reverse run, input `01` gave −0.0675. The sign was right, but the signal needed to reach −0.85.

2. **Four rings.** The [older schematic](target_tile2x2_lvs.spice) can divide four objects into two pairs. All 21 register reads at −40, 27 and 85 °C cut four of six links, the most possible. At each temperature the answer switched between two equally good partitions. This fails a requirement to hold a particular split. The [newer drawing](target_tile2x2_v2.gds) has different pins.
3. **Mesh.** The [21 simulations](../spice/verify_mesh2x2_pex.py) returned measurable waveforms. They have no pass limit for frequency or power.

[Verification files](../.local/layout-evidence.zip) include the drawings, reference circuits, logs and a replay program. The checks use Magic 8.3.710 and Netgen 1.5.335 with SKY130A. They do not establish fabrication readiness or validate the separate [inference experiment](../inference.html#chip).
