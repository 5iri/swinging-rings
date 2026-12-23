# SKY130A 16-node oscillator tile

The programmable 4×4 King's graph recovered two stored images from selected four-pixel corruptions at nominal TT. With the same physical edge banks programmed for Max-Cut, the default nominal partition cut 28 edges out of an exact optimum of 30. Only six nodes met the internal phase-readout criterion on that run. None of the six baseline Max-Cut trials qualified as solves. Increasing SHIL gain to 0.17 and subtracting 65 mV from the array bias yielded a qualified nominal solution at 2,489 pJ. The same settings fell below the readout margin on mismatch seed 1.

## Fixed-fabric stress matrix

The readout uses ring 0. Recall gets one global orientation from the known input cue. All trials below passed the input-write check for all 16 rings. Power is mean VDD draw after cue release. Energy includes cue writing, release, computation and observation through 1.8 µs. A miss still spends the reported energy.

| Task | Temperature | Mismatch seed | Array trim | Score / optimum | Qualified nodes | VDD power (µW) | Full attempt (pJ) |
|---|---:|---:|---:|---:|---:|---:|---:|
| recall | 27°C | 0 | 0 mV | 16/16 | 16/16 | 1,501 | 2,572 |
| recall | 27°C | 1 | 0 mV | 8/16 | 12/16 | 1,547 | 2,645 |
| recall | 27°C | 2 | 0 mV | 12/16 | 16/16 | 1,505 | 2,578 |
| recall | 27°C | 3 | 0 mV | 12/16 | 16/16 | 1,499 | 2,568 |
| recall | -40°C | 0 | 0 mV | 16/16 | 2/16 | 1,068 | 1,809 |
| recall | -40°C | 0 | 20 mV | 16/16 | 16/16 | 934 | 1,594 |
| cut | 27°C | 0 | 0 mV | 28/30 | 6/16 | 1,588 | 2,711 |
| cut | 27°C | 1 | 0 mV | 30/30 | 1/16 | 1,631 | 2,779 |
| cut | 27°C | 2 | 0 mV | 30/30 | 1/16 | 1,597 | 2,725 |
| cut | 27°C | 3 | 0 mV | 26/30 | 2/16 | 1,590 | 2,714 |
| cut | -40°C | 0 | 0 mV | 26/30 | 1/16 | 1,118 | 1,888 |
| cut | -40°C | 0 | 20 mV | 26/30 | 1/16 | 973 | 1,657 |

The nominal 27°C recall result is an exact complement when read against the master reference. An application that requires absolute phase would score 0/16 on this trial. Against ring 0 and oriented once from the cue, both stored images reached 16/16 in separate nominal runs. Pattern 1 also passed with a second corruption (cue seed 31). Seeds 2 and 3 of the mismatch recall matrix locked all nodes relative to ring 0 while retaining four wrong pixels each. The three mismatch seeds reuse the same input corruption and provide a diagnostic sample.

## What broke at scale

- **Recall connectivity.** Clipping the sum of two binary Hebbian outer products turns off all connections between nodes where the images agree and nodes where they disagree. The resulting two eight-node components can choose their phase independently. The optional 0–15 link stays within one component. The trial table records matches in each component after a single global orientation. Selecting two different non-complementary patterns with this same weight rule still introduces an agreement/disagreement partition.
- **Degree and frequency.** With both injection and SHIL disabled at TT, degree-3 corners ran at 23.25 MHz, degree-5 edges at 21.98 MHz, and degree-8 interiors at 20.85–20.88 MHz. Enabling all negative couplers with SHIL still off brought all data nodes to 18.44 MHz. Enabling nominal SHIL moved them to 27.22–30.23 MHz against a 21.54 MHz master. These controls show contributions from physical loading and enabled drive. The bench does not measure individual coupler currents or buffered I/Q power imbalance.
- **Cold trim.** At −40°C, adding 20 mV of array-only trim took recall from two qualified nodes to 16 and reduced attempt energy from 1,809 to 1,594 pJ. Max-Cut still qualified one node at either setting. Carrying the XOR trim over to the larger tile worked for this recall case only.
- **Max-Cut tuning.** A nominal 40 mV trim reached the exact 30-edge optimum, with all 16 node frequencies within 0.001 MHz of one another. Only eight nodes met the two-window internal readout gate, and ten met the master-reference gate. The 2,286 pJ spent on this trial is an attempt cost. The optional shortcut increased the exact optimum to 31. The baseline shortcut trial scored 27/31 with two internally qualified nodes.
- **Qualified Max-Cut at nominal TT.** With gain 0.17 and a 65 mV offset, the nominal seed-13 cut reached 30/30, with 16/16 nodes qualified against ring 0 and 12/16 against the master. The tile consumed 1,449 µW after writing, with 0.62–1.20 V² final AC swing across the nodes. A held-out starting partition (cue seed 31) also cut 30 edges with 16/16 relative and 12/16 absolute nodes qualified at 2,489 pJ. Mismatch seed 1 also cut 30 edges but only two nodes qualified against ring 0. At −40°C the same gain and trim cut 28 edges with one qualified node and consumed 1,741 pJ.
- **Energy and training.** At 27°C the baseline nominal recall used 2,572 pJ for one qualified output under the fixed observation schedule. The integration includes the 16 rings, reference ring, isolation buffers and both physical edge banks on VDD. The behavioral SHIL generator, bias/reset drivers, configuration, physical readout and off-chip training are outside this total. An energy advantage over a digital implementation requires a matched end-to-end comparison. The host computes weights in this experiment. No separate training ASIC is required to reproduce it.

## Measurement and reproduction

The 42 programmable edge locations each contain positive and negative gm banks. The control code enables either bank or disables both. A shared reference loads the cue through reset switches for 200 ns. Coupling ramps on from 201 to 210 ns, then SHIL ramps on from 500 to 700 ns. The optional shortcut adds a 43rd location. Binary cut starts and recall cues use seed 13 unless specified. The exact cut optimum is enumerated over 32,768 partitions with one bit fixed by symmetry.

The scorer uses time-weighted, DC-centered correlations and AC mean-square differential swing. The write window is 90–200 ns. Both the 1.0–1.4 µs and 1.4–1.8 µs windows must clear |correlation| ≥ 0.85 and swing ≥ 0.10 V² for each node and its swing reference, with consistent correlation sign. Frequency must agree within 3% in the last window. A solve requires a verified write, all 16 qualified nodes and the exact task result. The reference I buffer drives the reset switches on all 16 rings while its Q counterpart has no reset fan-out. Both isolation buffers stay biased at 0.72 V during reference-ring bias sweeps. The per-node and master pre-SHIL frequencies cover 210–500 ns, when programmed coupling is already active. The two windows and digital phase-sign decoding are measurement choices, and physical latch timing remains untested.

The [trial data](tile4x4_trials.csv) give every setting, both readout scores, frequency and swing ranges, and energy by interval. The [per-node data](tile4x4_nodes.csv) give degree, active degree, frequency before SHIL and at readout, AC swing, write quality and both phase correlations. Join on the trial ID. Each invocation of the [runner](run_tile4x4.py) retains the generated netlist, model selection, simulation log, waveforms and scores in a distinct output directory.

Tests used ngspice-47 and SKY130A installation c6d73a35f524070e85faff4a6a9eef49553ebc2b. Set PDK_ROOT to the directory containing sky130A or use the default ~/.volare. Examples below reproduce individual rows. Exit 0 indicates an accepted solve. A scored miss exits 1 and retains its measurements.

```sh
python spice/run_tile4x4.py --task recall --out /tmp/tile
python spice/run_tile4x4.py --task recall --temp -40 --offset 0.020 --out /tmp/tile
python spice/run_tile4x4.py --task recall --pattern 1 --cue-seed 31 --out /tmp/tile
python spice/run_tile4x4.py --task cut --seed 2 --out /tmp/tile
python spice/run_tile4x4.py --task cut --offset 0.040 --out /tmp/tile
python spice/run_tile4x4.py --task cut --amplitude 0.17 --offset 0.065 --out /tmp/tile
python spice/run_tile4x4.py --task cut --shortcut --out /tmp/tile
```
