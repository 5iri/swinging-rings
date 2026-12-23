# Transistor SHIL and temperature-tracking bias

Two circuits run on the same-die sequential XOR and the 16-node Max-Cut benchmarks with one fixed geometry across temperatures. The AC-coupled circuit removes the earlier behavioral squaring operation and array-only gate-voltage offset. A 2 × 6 µm MIM and one fixed differential output orientation gave 4/4 strict XOR decisions at 27°C and 85°C and 2/4 at −40°C. The 16-node cut did not meet the full readout criterion across temperatures.

The follow-up with twice the original coupler tail width passed all four XOR correlation checks in both input orders at each temperature. A dedicated input buffer and 160 ns of extra settling per case also qualified the transistor mux/DFF integration at those three temperatures with 248/248 correct clock samples. The consolidated report contains the timing and energy costs. [Follow-up measurements](rev1_characterization.md)

## Fixed-geometry TT simulations

Power includes the VDD draw of the REF, buffers, steering circuit or AC driver and full oscillator network. The XOR value averages the four decision windows. The cut value averages the 1.6 µs window after cue release. The current probes measure the sum of the four main NMOS tail branches in the XOR output ring or Max-Cut ring 0. Pre and post windows represent different phases of the normal schedule and can include a settling contribution.

| Circuit | Workload | °C | Output qualification | REF bias (V) | Pre tail (µA) | Post tail (µA) | VDD (µW) |
|---|---|---:|---|---:|---:|---:|---:|
| steering | XOR | -40 | 0/4 signs, 0/4 strict | 0.73 | 13.26 | 14.93 | 325.14 |
| steering | XOR | 27 | 4/4 signs, 0/4 strict | 0.71 | 19.12 | 18.30 | 404.94 |
| steering | XOR | 85 | 4/4 signs, 0/4 strict | 0.69 | 23.24 | 21.08 | 472.21 |
| steering | CUT | -40 | 26/30 cut, 2/16 readable | 0.73 | 13.60 | 15.77 | 772.31 |
| steering | CUT | 27 | 28/30 cut, 6/16 readable | 0.71 | 18.78 | 19.95 | 992.32 |
| steering | CUT | 85 | 26/30 cut, 6/16 readable | 0.69 | 23.08 | 23.02 | 1187.61 |
| AC | XOR | -40 | 3/4 signs, 3/4 strict | 0.76 | 27.45 | 27.48 | 603.99 |
| AC | XOR | 27 | 4/4 signs, 0/4 strict | 0.74 | 32.00 | 31.98 | 727.21 |
| AC | XOR | 85 | 4/4 signs, 1/4 strict | 0.73 | 35.30 | 35.42 | 833.00 |
| AC | CUT | -40 | 30/30 cut, 5/16 readable | 0.76 | 26.76 | 27.04 | 1346.14 |
| AC | CUT | 27 | 28/30 cut, 4/16 readable | 0.74 | 31.41 | 31.74 | 1654.53 |
| AC | CUT | 85 | 28/30 cut, 2/16 readable | 0.73 | 34.79 | 34.99 | 1925.61 |

The XOR bench requires at least 0.10 V² differential signal and signed correlation of at least 0.85 in each decision window. Cut uses the [existing tile qualification](tile4x4_results.md) against ring 0. The full-attempt tile energies include initialization and observation through 1.8 µs. The external enable sequence, XOR input mux and configuration/readout in these overlays remain bench stimuli.

## Two implementations

- **Current steering.** A resistor-fed PMOS mirror sets the DC reference. Two source-follower pairs detect the larger rail in I and Q. A PMOS differential pair steers its source current between an array diode and a dump branch. With the ramp low, CMOS transmission gates connect both steering gates to one voltage. Steering balances total source current by design, but finite headroom, unequal drain voltages and downstream mirror transfer allow different REF and data tail currents. This version uses a lumped 150 kΩ resistor. Its supply-derived REF bias varies with temperature.
- **AC injection.** A PDK 0.69 µm high-poly resistor, 176 µm long, biases a PMOS/NMOS mirror. Both the array and the REF take the same static gate bias. Differential peak detectors, a differential amplifier, a NAND enable and a CMOS output driver produce the modulation waveform. Each array delay-cell tail receives charge through a 2 × 3 µm SKY130 MIM capacitor. Reference stages and buffers carry the same MIM geometry with the drive side grounded. Over a period that returns the capacitor to the same charge, its net injected charge is zero. Voltage-dependent tail-device current, frequency pulling and transient bias shifts are separate measurable effects. The ideal external enable and 1.8 V supply remain. Temperature changes the physical models only.

## Controlled nominal XOR comparisons

- **Enable held low.** Four signed correlations +0.337, -0.357, -0.412, +0.346. 4/4 correct signs and 0/4 strict. The aggregate MIM branch averaged -0.001 µA with 5.0 µA RMS over 9 REF periods.
- **2 × 3 µm MIM.** Four signed correlations +0.381, -0.460, -0.765, +0.408. 4/4 correct signs and 0/4 strict. REF 30.40 MHz, drive 60.81 MHz. The aggregate MIM branch averaged -0.208 µA with 318.2 µA RMS over 9 REF periods.
- **I and Q exchanged at SHIL detector.** Four signed correlations -0.043, +0.077, +0.068, -0.059. 0/4 correct signs and 0/4 strict. REF 30.32 MHz, drive 60.62 MHz.
- **2 × 6 µm MIM.** Four signed correlations -0.987, +0.962, +0.951, -0.987. 0/4 correct signs and 0/4 strict. REF 33.52 MHz, drive 67.04 MHz. The aggregate MIM branch averaged 0.061 µA with 385.6 µA RMS over 9 REF periods.

In the same first-case measurement window, disabling and enabling the base AC driver gave 31.942 and 31.984 µA respectively (+0.13%). This paired comparison isolates the effect of enabling the drive with the rest of the design and stimulus fixed.

## Frozen output wiring with larger MIM geometry

At 27°C, doubling MIM length gave XNOR on the original output pins. We then exchanged the two output pin labels in the physical circuit wiring while preserving the original XOR checker. This choice used the nominal TT observation. It is frozen across all three temperatures below. No case-specific or temperature-specific decoding is used.

| °C | Signed correlations, 00 / 01 / 10 / 11 | Signs | Strict | Energy for 4-case sequence |
|---:|---|---:|---:|---:|
| -40 | +0.990, +0.806, +0.846, +0.990 | 2/4 | 2/4 | 2000 pJ |
| 27 | +0.987, -0.962, -0.951, +0.987 | 4/4 | 4/4 | 2392 pJ |
| 85 | +0.980, -0.981, -0.978, +0.980 | 4/4 | 4/4 | 2719 pJ |

At 27°C the same 2 × 6 µm geometry yielded a cut of 28/30 with 6/16 internally qualified nodes and 2632 pJ per attempt. The loaded SHIL driver peaked at 0.226 V and pulsed at 67.06 MHz. The 2 × 3 µm geometry reached 1.805 V on the same tile at TT. This comparison includes the effects of changed REF frequency and detector timing as well as capacitance.

A fixed 1.5× tail width on all coupler banks, with the same 2 × 6 µm MIM and crossed output, yielded +0.977, -0.978, -0.590, +0.977 at -40°C, or 4/4 correct signs and 3/4 strict.

A tile-only non-inverting two-inverter buffer, with 3/6 and 24/48 µm NMOS/PMOS widths, isolated the original output from the common MIM bus. At 27°C the loaded peak-to-peak drive measured 1.798 V, the cut scored 28/30 and 1/16 nodes qualified at 2813 pJ for the attempt. This test includes both inverters in the VDD energy.
 
## Reproduce

From the repo root, with ngspice-47 and the installed SKY130A (PDK version c6d73a35f524070e85faff4a6a9eef49553ebc2b):

```sh
python spice/physical_shil_run.py --task xor --mode ac --temp -40 --out /tmp/ps
python spice/physical_shil_run.py --task cut --mode ac --temp 27 --out /tmp/ps
python spice/physical_shil_run.py --task xor --mode steer --temp 85 --out /tmp/ps
python spice/physical_shil_run.py --task xor --mode ac --enable 0 --out /tmp/ps
python spice/physical_shil_run.py --task xor --mode ac --swap --out /tmp/ps
python spice/physical_shil_run.py --task xor --mode ac --cap-length 6 --out /tmp/ps
python spice/physical_shil_run.py --task xor --mode ac --cap-length 6 --cross-output --temp -40 --out /tmp/ps
python spice/physical_shil_run.py --task xor --mode ac --cap-length 6 --cross-output --coupler-scale 1.5 --temp -40 --out /tmp/ps
python spice/physical_shil_run.py --task cut --mode ac --cap-length 6 --boost --temp 27 --out /tmp/ps
```

Each invocation creates a fresh deck with local copies of the circuit and a full transient log. A scored miss exits 1 and writes result.json. The cut run also produces per-node measurements. The [archived measurements](physical_shil_results.json) use volts, amperes and °C for bias, tail current and temperature. Frequency, power and energy fields carry units in their names. The complete XOR attempt covers four sequential cases over 3.3 µs. These results cover nominal TT transistor models in schematic-level simulations.
