# SKY130A Rev-1 circuit characterization

The integrated same-die XOR now passes all four inputs in both orders at −40°C, 27°C and 85°C with one fixed physical bias/SHIL design, dedicated input buffer, transistor muxes and a clocked DFF. All 248 sampled bits were correct at nominal process. The 16-node Max-Cut result still depends on which SHIL implementation drives the tile.

## Reciprocal quadrature edge

A directed gm injector takes the inverted Q tap of ring A into the I tap of B. The reciprocal injector takes B's Q tap into A's I tap. The sign convention is positive when B's rising differential-I crossing leads A's. The analyzer measures each crossing against adjacent crossings of A. Swapping both injector polarities tests the opposite sign; it is a wiring control outside the four programmable Rev-1 states.

At 27°C TT with matched ring sizes, the fixed-wiring pair measured +90.00° and −90.00°. With B's device scale set to 1.05, +jK measured +90.98°, +90.94° and +91.06° at −40°C, 27°C and 85°C, respectively (rounded). The separate 27°C mismatch seed also passed both polarities. Transistor sizing changes frequency by an amount that depends on loading. The CSV records the actual two free-running frequencies before coupling for each trial.

All ten enabled trials passed a ±15° bound on every measured edge in the final 650 ns, ≤1% frequency difference, and ≥0.6 V differential peak-to-peak on both rings. Neither disabled control satisfied that combined test. The 2 µs energy entry covers VDD for the pair with externally supplied bias gates.

[Fixed-pair bench](tb_jk_pair.spice) · [Pair runner](run_jk_pair.py) · [Trial measurements](jk_pair_results.csv)

## Writable two-bit edge

The six electronic terminals used for programming and bias are serial data, clock, apply, coupling bias, supply and ground. A two-flip-flop shift register holds the code. Lowering apply turns the coupling tail off during a write. Two rising clocks load the MSB then LSB. Raising apply enables the selected mode. The stored code persists while power remains on. Every trial writes 00 (off), 01 (+K), 10 (−K), 11 (+jK), then 01 again, with the same pair of rings oscillating throughout.

At nominal TT the two bit voltages and tail enable were correct in every epoch. Across all enabled nominal epochs the worst phase error ranged from 1.20° to 2.72°. While disabled the rings ran at 24.21 and 24.88 MHz. All five epochs also qualified at −40°C, at 85°C, and on the sampled 27°C TT mismatch die. The largest phase error across all enabled epochs in these four runs was 2.85°. This test covers one writable edge. The 42-edge tile uses external settings in its existing configuration bench.

[Writable transistor edge](rev1_edge.spice) · [Serial rewrite runner](run_rev1_edge.py) · [All 20 programming epochs](rev1_edge_results.csv)

## Clocked tile, readout and frozen neuron

At 27°C TT, 16 physical DFFs and a shared ring-0 quadrature clock recorded the same optimal 30-edge partition in eight successive samples. All 16 analog nodes met the existing ring-relative test. VDD energy for the full 1.8 µs attempt was 2,917 pJ, up 428 pJ (17.2%) from the 2,489 pJ run without the DFFs. On mismatch seed 1, all nine physical samples also held the optimum, but only three nodes met the analog phase-margin criterion. The trial therefore failed the combined qualification. [Mismatch trajectory](clocked_tile_mismatch_result.json)

Both nominal runs use the tuned behavioral SHIL gain of 0.17 and array trim of 65 mV. The cold, room and hot trials of the new physical bias/SHIL source are a separate experiment.

The stand-alone clocked readout met the 0.5% loading target at nominal process across the three temperatures with a maximum shift of 0.481% for two sense taps. The smallest frozen-neuron vote failed at −19.43% measured detuning, while larger margins passed. Its supply integration includes the physical bias, SHIL, muxes and DFF. Device mismatch and timing uncertainty remain relevant to system-wide energy per successful solve.

[Clocked tile measurement](clocked_tile_result.json) · [Receiver, mux and setup/hold measurements](phase_io_results.md) · [Frozen-neuron trials and energy breakdown](frozen_neuron_results.md) · [Physical SHIL and bias experiments](physical_shil_results.md)

## Fixed physical SHIL geometry

A shared current bias and AC injection through a 2 × 6 µm MIM capacitor per oscillator stage eliminate the programmed temperature offset. Doubling the widths of the coupler tail transistors and exchanging the two exported XOR sense wires yielded the following same-die forward-sequence results. Geometry, wiring and input weights are identical across temperatures. The cold point was used to select the width. Nominal-process simulations establish operation at the listed temperatures. They do not establish mismatch yield or a continuous operating-temperature range.

| Temperature | Correlation for 00 | 01 | 10 | 11 | VDD energy for the four-input sequence |
|---|---:|---:|---:|---:|---:|
| −40°C | +0.898 | −0.973 | −0.968 | +0.973 | 2.408 nJ |
| 27°C | +0.941 | −0.941 | −0.935 | +0.942 | 2.807 nJ |
| 85°C | +0.923 | −0.920 | −0.918 | +0.926 | 3.166 nJ |

The reverse input sequence also passed every case at every temperature (24/24 correlations across the two orders). These runs keep the original input mux and correlation readout to isolate the SHIL and coupler change. With that same drive on the 16-node Max-Cut tile, all three temperatures scored 28/30; only 3, 8 and 8 nodes, respectively, met the internal phase-margin gate. A separate driver-sizing test at the original coupler width increased loaded SHIL swing from 0.230 to 1.798 V while the cut remained 28/30. All geometry comparisons use the unchanged strict correlation threshold.

A second integration replaces the ideal port muxes with complementary transmission gates and adds a real quadrature-clocked output DFF. With the 2× couplers, directly sharing the REF output between both muxes failed the strict criterion at each temperature. A dedicated transistor input buffer restored strict forward operation at 27°C and 85°C (42/42 and 50/50 bit samples). At −40°C it produced 31/32 correct samples, with one input case at −0.780 correlation. Each mode uses the original 320 ns decision windows and requires a valid output rail 2 ns after each clock.

The first cold bit after switching input was the limiting sample. A further fixed-width sweep reached 4/4 analog correlations at 2.4× while still missing one early digital sample. We kept the 2× geometry and instead added **160 ns of settling per input** at every temperature. This is a new 3.94 µs transistor transient per four-input sequence. Reset pulses, anneal ramp, 320 ns measurement windows, logic rails and correlation gates retain their original widths and thresholds. All six runs passed with the physical muxes, dedicated input buffer and clocked DFF.

| TT temperature | Strict inputs across forward and reverse | Correct DFF samples | Minimum absolute correlation | VDD energy per four-input sequence |
|---|---:|---:|---:|---:|
| −40°C | 8/8 | 64/64 | 0.974 | 3.129–3.133 nJ |
| 27°C | 8/8 | 84/84 | 0.946 | 3.632–3.633 nJ |
| 85°C | 8/8 | 100/100 | 0.925 | 4.075–4.077 nJ |

This corresponds to 0.78–1.02 nJ per XOR input averaged over each sequence. The VDD integration includes the physical bias/SHIL generator, rings, input buffer, muxes and readout. External timing/pin drive and layout parasitics are outside this boundary. The 248 edges come from six deterministic transient simulations; this configuration has no mismatch-yield estimate. Original and failed intermediate settings are retained in the trial records.

[Fixed-drive trial records](rev1_fixed_drive_results.json) · [Circuit and driver controls](physical_shil_results.md)

## Connected recall

The three templates are vertical stripes (1100110011001100), horizontal stripes (1111111100000000) and quadrants (1100110000110011). The clipped Hebbian rule activates all 42 physical edge locations. The minimum signed local fields of the three ideal patterns are +1, +1 and +3. Each transistor run flips two input bits (cue seed 13), at 27°C TT with gain 0.17 and trim 65 mV. Every trial passed the input write check and all 16 rings qualified against ring 0. Vertical stripes and quadrants recovered all 16 pixels. Horizontal stripes recovered eight, ending at the global complement of the quadrant pattern. Thus connectivity and a correct write still leave a competing attractor in this test. [Three measured trajectories](connected_recall_results.json)

## Reproduction

Use ngspice-47 and the installed SKY130A model library. Both pair runners accept PDK_ROOT or --pdk-root and save the actual deck, log, waveforms and measurement CSV in a fresh output directory. The original single-ring, signed-pair and nine-ring XOR regressions passed with the calibrated BSIM3 models and at 27°C SKY130A TT. The same-die SKY130A XOR passed four of four cases in both forward and reverse orders. Historical tile waveforms also reproduced their original recall and cut scores and energy.

```sh
python spice/run_sky130.py --out /tmp/regression
python spice/physical_shil_run.py --task xor --mode ac --cap-length 6 --coupler-scale 2 --cross-output --temp -40 --out /tmp/drive
python spice/physical_shil_run.py --task xor --mode ac --cap-length 6 --coupler-scale 2 --cross-output --clocked-io --isolate-inputs --extra-settle-ns 160 --reverse --temp 27 --out /tmp/drive
python spice/run_jk_pair.py --off-control --out /tmp/jk
python spice/run_jk_pair.py --scale 1.05 --temp -40 --out /tmp/jk
python spice/run_jk_pair.py --scale 1.05 --temp 85 --out /tmp/jk
python spice/run_jk_pair.py --scale 1.05 --seed 1 --out /tmp/jk
python spice/run_rev1_edge.py --out /tmp/serial
python spice/run_tile4x4.py --task recall --templates 1100110011001100 1111111100000000 1100110000110011 --pattern 1 --flips 2 --amplitude .17 --offset .065 --out /tmp/connected
python spice/run_tile4x4.py --task cut --amplitude .17 --offset .065 --clocked --out /tmp/clocked
```
