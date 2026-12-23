# energy, mismatch, and readout notes

coupled oscillators on sky130 actually lock and compute—the hard part isn't getting kuramoto dynamics on transistors, it's beating plain cmos on energy and mismatch once you count bias current, settling time, and phase readout.

## 1. where the energy goes in coupled rings

oscillators burn static bias current continuously while they run and settle. in our sky130a ngspice benches at 1.8 V and 27°C:

| circuit | task | result | energy per trial |
|---|---|---|---:|
| 3 repelling rings (`-K` loop) | 3-input arrival order | 7/7 nominal, 6/7 mismatch | ~280 pJ (1.2 µs) |
| 3 flip-flops + vote (digital) | 3-input arrival order | 7/7 nominal, 7/7 mismatch | 0.229 pJ |
| 2 coupled rings (`rev1_edge`) | compare two voltages | 8/8 on ±8/±24 mV | 84.48 pJ |
| strongarm latch (digital) | compare two voltages | 8/8 on ±8/±24 mV | 0.160 pJ |
| 7-ring xor (physical ac-mim shil) | 4-input sequential xor | 4/4 both orders (−40/27/85°C) | 2,408–3,166 pJ (4 cases) |
| 16-ring 4×4 tile + 16 dffs | max-cut (42 edges) | 30/30 nominal tt | 2,917 pJ (1.8 µs) |

even in just the 30 ns window between the first start and turning coupling on, the three rings and phase readers already spent 6.84 pJ vs 0.151 pJ for the digital arrival vote.

## 2. coupling vs readout

a few things kept showing up across the benches:

- **reading 1 bit throws away the dynamics.** in the [three-ring loop](spice/comparisons/README.md), the rings turn three closely spaced starts into an evenly spaced 120° rhythm. collapsing that down to one order bit throws away the rhythm and lets three ordinary flip-flops match the answer for 1,000× less energy.
- **coupling doesn't automatically help classification.** when we sampled 8 voltages at the end of a digit from two coupled rings (trained on 3,200 mnist-1d examples, tested on 10,000), the rings gave 9,995 distinct patterns at 20.94 pJ mean pin energy, yet a linear vote only got 2,634 / 10,000 right. turning off both coupling links and retraining got 2,621—coupling fixed 908 mistakes and broke 895 right answers (+13 net).
- **readout drops signals that made it through the stack.** in the 4-layer switching ring stack ([inference.html#film](inference.html#film)), flipping one input changed the target in all 128 pairs, but the stored readout only changed in 14.

## 3. mismatch and layout parasitics

transistor mismatch and wiring capacitance are the main bottlenecks going from small demos to a real array:

- **mismatch (`tt_mm` / `ss_mm` / `ff_mm`):** on the 3-ring order test, all three mismatch runs dropped from 7/7 to 6/7 (the rings locked cleanly into the wrong cyclic order, so all three phase readers agreed on the wrong answer). on the 16-node max-cut tile, mismatch seed 1 still got 30/30 on the dffs, but only 1–3/16 rings passed the strict analog phase-margin gate.
- **degree skew:** in the 4×4 king's graph, corner rings (degree 3) free-ran at 23.25 MHz while interior rings (degree 8) ran at 20.85 MHz because of coupler loading, so arrays need dummy load padding (`dummy_load_cell_v2`) to keep free-running frequencies matched.
- **bus parasitics vs local mesh:** the central-bus `kuramoto_xor_core` layout picked up ~107 fF wire load and 5.8 fF crosstalk, which broke default-bias operation until retuned (`knob-5`). moving to abutted local-mesh tiles (`mesh2x2_local`, `quad_tile_2x2`) keeps neighbor wires short and cuts that load way down.

## 4. what would make coupled oscillators pay off

if inputs and outputs are already digital bits on a clock, plain cmos wins on energy and reliability for small problems. coupled oscillators only start to make sense if:

1. the problem is genuinely combinatorial/coupled (e.g. larger ising/max-cut graphs where parallel continuous relaxation beats iterative digital search), or the front-end signal is already analog/rf so you avoid adc conversion on every node,
2. free-running frequency spread across mismatch and degree is trimmed or padded tightly enough that locking doesn't need huge overdrive current, and
3. the phase readout + shil driver energy is budgeted together with the array from the start, not added after.

[circuit comparisons](spice/comparisons/README.md) · [rev-1 characterization](spice/rev1_characterization.md) · [16-node tile results](spice/tile4x4_results.md) · [layout audit](layout/tapeout_swarm_master_report.md)
