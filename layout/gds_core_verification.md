# Independent Verification & Pin-Level Audit of `kuramoto_xor_core.gds`

## 1. Artifact Revision Reconciliation & GDS-Readback Sign-Off

The independent audit in `/tmp/kuramoto-review.hJ9QPW` read back the **v0.1** GDS (`SHA-256 82fafa8b7e76dc0d1bad1cf5b059a684a8f841c9ad97ed1bcbadc3394b9414e7`, 305 devices) against the **v0.2** reference netlist `layout/ref_xor_chip_lvs.spice` (404 reduced devices after adding tied-off outer dummy fingers), causing the `305 vs 404` mismatch.

Current synchronized **v0.2** artifacts on disk:

| File | SHA-256 |
|---|---|
| `layout/kuramoto_xor_core.gds` | `79ee9fc3510fec6fb12cfc6e364b9f3e20e2e07fc69af46f2e437b4a7655268d` |
| `layout/ref_xor_chip_lvs.spice` | `6a31edb957d546b5107d7c59a7a40573c41bb707d845d0662bd8f9c37ff9f367` |
| `layout/diff_ring_osc4_core.gds` | `36e8d56547bc4684190158fb99552c5bd46c4058b095796f945b9635fa83c648` |
| `layout/diff_delay_cell.gds` | `b7e6e0717d8ce508447393ebeb39e4ec0e3be5e62bc9a5be3eebcd20a7ee2c31` |
| `layout/coupler_gm_1way.gds` | `27cdf7b868fac4195f7eb0a55e716678923667e47581523e17e81b6dc6f1868e` |
| `layout/ref_lvs.spice` | `cd644dda8a1a0645d806e6b16754aeea12929ef5896e8a728888b28db47e39e5` |

Independent `gds read` verification of `layout/kuramoto_xor_core.gds` (`79ee9fc3...`) against `layout/ref_xor_chip_lvs.spice` (`6a31edb9...`):
- **Magic `drc(full)`:** `0` errors.
- **Netgen LVS:** `Final result: Circuits match uniquely.`
  - `sky130_fd_pr__nfet_01v8`: `802 -> 236` (GDS) vs `469 -> 236` (schematic)
  - `sky130_fd_pr__pfet_01v8`: `224 -> 168` (GDS) vs `168` (schematic)
  - Reduced devices: **`404` vs `404`** (`1,026` physical fingers), **`121` vs `121` nets**, all **14 pins** matched cleanly.

## 2. Coupling-Sign & Global-Minimum Audit

1. **Physical differential wiring vs. `spice/tb_xor_samedie.spice`:** All 21 XOR edges (27 `coupler_gm_1way` instances) match `tb_xor_samedie.spice` edge-for-edge (`ip_a/in_a` straight = `+K`, swapped = `-K`, `vk=vss` = `OFF`).
2. **Static sign check, corrected December 13.** For each input pair, set the reference spin to +1. Minimize over the four active hidden spins by summing the negative absolute values of their signed input fields, including the trial output. With equal weights the XOR value gives −8 and its opposite gives −4 for all four pairs. The [test reads the coupler signs](../spice/test_readout.py) directly. This binary calculation cannot establish which state the loaded analog circuit will reach. The XNOR observations below are still real observations from those runs.

## 3. Extracted Full-Core Bus Parasitics (`audit_pex.spice`)

Full-core GDS-readback PEX exposed severe Stage-4 routing parasitics invisible in single-ring PEX:
- Internal ring stages (`Xout/qn`): `12.23 fF`
- Stage-4 bus rails: `out_p = 106.73 fF`, `out_n = 94.50 fF` (`12.2 fF` P/N asymmetry), `ref_n = 80.97 fF`, `ref_p = 80.57 fF`, `Xh0..Xh4 = 63.0–76.5 fF`.
- Differential rail-to-rail cap (2× Miller): `out_p <-> out_n = 26.19 fF` (`52.4 fF` Miller), `ref_p <-> ref_n = 19.53 fF` (`39.1 fF` Miller).
- Unintended inter-oscillator capacitive crosstalk across the unshielded 141 µm M4 bus + 122 M3 taps: `out_p <-> ref_p = 5.79 fF`, `out_n <-> ref_n = 5.92 fF` (parasitic `+K` feedthrough across the `OFF` edge `Xc_0_8`), plus `4.5–7.15 fF` between `out_p/n` and `Xh0..Xh4`.

## 4. Pin-Level Sequential 4-Input XOR Results (`spice/verify_gds_xor_core.py`)

Bench: strictly external 14 pins, `0 → 1.8 V` power-up ramp, zero internal `.ic` or reset forces, back-to-back `800 ns` windows (`480 ns` settle + `320 ns` score), SKY130A transistor input drivers (`diff_iso_buf` / `phase_sense` + `phase_mux`) and output load (`phase_sense` + `10 fF` per rail). Energy includes core + driver supplies.

| Run | DUT | Temp / Corner | Order | `vbias_arr / ref` (V) | `vk` (V) | Driver | SHIL | Pol pass | Swing pass | Strict pass (`\|corr\|≥0.85`) | `corr` (`00/01/10/11` or rev) | `f_ref / f_out` (MHz) | Avg E/dec (pJ) |
|---|---|---|---:|---:|---:|---|---|---:|---:|---:|---|---|---:|
| Base-0 | Schematic | 27 °C TT | fwd | 0.72 / 0.72 | 0.72 | `iso_buf` | off | 1/4 | 4/4 | **0/4** | `-0.057 / -0.044 / +0.025 / -0.088` | `56.6 / 36.2–56.2` | 451.9 |
| Base-0 | Schematic | 27 °C TT | rev | 0.72 / 0.72 | 0.72 | `iso_buf` | off | 1/4 | 4/4 | **0/4** | `-0.099 / +0.031 / -0.032 / -0.057` | `56.6 / 36.7–52.9` | 452.1 |
| Base-0 | GDS PEX | 27 °C TT | fwd | 0.72 / 0.72 | 0.72 | `iso_buf` | off | 2/4 | **0/4** | **0/4** | `+0.010 / +0.015 / -0.040 / -0.222` | `25.5 / 16.7–24.9` | 408.7 |
| Base-0 | GDS PEX | 27 °C TT | rev | 0.72 / 0.72 | 0.72 | `iso_buf` | off | 1/4 | **0/4** | **0/4** | `-0.114 / +0.013 / +0.010 / +0.030` | `25.5 / 16.7–24.6` | 408.6 |
| Knob-1 | Schematic | 27 °C TT | fwd | 0.72 / 0.72 | 0.60 | `iso_buf` | off | 4/4 | 4/4 | **0/4** | `+0.028 / -0.764 / -0.595 / +0.077` | `57.0 / 53.7–57.0` | 313.6 |
| Knob-1 | GDS PEX | 27 °C TT | fwd | 0.72 / 0.72 | 0.60 | `iso_buf` | off | 3/4 | **0/4** | **0/4** | `+0.439 / -0.004 / +0.248 / +0.389` | `26.1 / 23.9–25.7` | 293.9 |
| Knob-2 | Schematic | 27 °C TT | fwd | 0.72 / 0.72 | 0.60 | `iso_buf` | `rect_2f` | 3/4 | 4/4 | **1/4** | `-0.110 / -0.860 / -0.712 / +0.312` | `73.5 / 69.8–73.4` | 442.2 |
| Knob-3 | GDS PEX | 27 °C TT | fwd | 0.85 / 0.85 | 0.65 | `iso_buf` | off | 1/4 | **4/4** | **0/4** | `-0.160 / +0.239 / +0.251 / +0.055` | `46.2 / 41.6–43.8` | 827.2 |
| Knob-4 | Schematic | 27 °C TT | fwd | 0.72 / 0.72 | 0.62 | `direct_mux` | off | 0/4 (4/4 XNOR) | 4/4 | **0/4** | `-0.755 / +0.160 / +0.045 / -0.753` | `51.5 / 51.5` | 306.1 |
| Knob-4 | Schematic | 27 °C TT | fwd | 0.72 / 0.72 | 0.62 | `fast_buf` | off | 0/4 (4/4 XNOR) | 4/4 | **0/4** | `-0.549 / +0.457 / +0.157 / -0.548` | `57.3 / 57.3` | 337.9 |
| Knob-5 | GDS PEX | 27 °C TT | fwd | 0.85 / 0.85 | 0.68 | `direct_mux` | off | **4/4** | **4/4** | **2/4** | `+0.835 / -0.631 / -0.871 / +0.997` | `40.5 / 40.9` | 820.6 |
| Knob-5 | GDS PEX | 27 °C TT | rev | 0.85 / 0.85 | 0.68 | `direct_mux` | off | **4/4** | **4/4** | **3/4** | `+0.995 / -0.865 / -0.067 / +0.872` | `40.3 / 41.0` | 819.2 |
| Knob-5 | GDS PEX | −40 °C TT | fwd | 0.85 / 0.85 | 0.68 | `direct_mux` | off | 4/4 | 4/4 | **0/4** | `+0.051 / -0.004 / -0.051 / +0.082` | `25.2 / 31.3` | 671.9 |
| Knob-5 | GDS PEX | 85 °C TT | fwd | 0.85 / 0.85 | 0.68 | `direct_mux` | off | 2/4 | 4/4 | **0/4** | `+0.475 / +0.216 / +0.680 / +0.365` | `51.2 / 51.2` | 940.4 |
| Knob-5 | Schematic | 27 °C TT | fwd | 0.85 / 0.85 | 0.68 | `direct_mux` | off | 3/4 | 4/4 | **0/4** | `+0.168 / -0.330 / -0.202 / -0.167` | `98.1 / 103.9–109.6` | 924.7 |

## 5. What the table establishes

The archived XOR layout passed its reported geometry and wiring checks. The best extracted run passed 3/4 inputs in reverse order and 2/4 forward under the same setting. Neither temperature extreme passed a strict case at that setting. Test reference loading, bus capacitance and initial conditions before attributing the failures to polarity. The static sign check gives no reason to swap output wires.

This is a separate circuit from the [4×4 candidate](failed-top/README.md).
