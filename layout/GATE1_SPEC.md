# Gate 1 Frozen Deliverable & Acceptance Specification — Kuramoto-SKY130 16-Oscillator Chip

**Date Frozen:** 2026-12-07 (Pre-Wave-4 freeze, aligned with Codex Gate-1 Audit `/tmp/codex_gate1/review.md`)

## 1. Shuttle Target, Boundary & Ownership
- **Target Shuttle / Carrier:** **SkyWater SKY130A Caravel / OpenFrame User Project Area** (`2.92 × 3.52 mm = 10.28 mm²`).
- **Local Submitter Boundary (Gates 1–8):** Complete, self-contained **analog+digital user macro GDS** (`kuramoto_chip4x4_top.gds`, target footprint `≤ 1.6 × 1.6 mm`) including:
  - `16× mim_ring_osc4` (`4×4` King's graph) + `1× REF mim_ring_osc4`
  - `42× tile_edge_cell_v2` (reciprocal signed `+1 / 0 / -1` with genuine analog `vk` bias + digital `en_pos/en_neg`)
  - `44× dummy_load_cell_v2` (local degree-8 equalization) + matched `REF` load + physical switched-MIM `ref_trim_bank`
  - `1× ps_det2f` + `4× ps_quad_buf` (open-loop quadrant AC-MIM SHIL drivers)
  - `16× phase_sense_dff_v2` (true rising-edge DFF samplers) + `1× readout_sr_16b_v2` (parallel snapshot + serial shift-out)
  - `1× spi_config_112b_v2` (112-bit shift + shadow latch with all 112 non-inverting `cfg_0..111` outputs + active clock/reset buffer tree)
  - Deep N-well (`dnwell`), dual P+ (`VSS`) / N+ (`VDD`) guard rings, M5 power ring/grid, and local metal fill/density compliance (`check_density.py` / `generate_fill.py`).
- **External Foundry / Shuttle-Side Ownership (outside local open-source scope):** Caravel harness integration (`user_project_wrapper` padframe/ESD cells), foundry proprietary Calibre DRC/OPC/CMP fill, and shuttle tapeout submission.

## 2. Supply Domains, Pinout & Serial Bit Map
- **Supplies:** Single `1.8 V` nominal (`1.71–1.89 V`, `±5%`) split into clean `VDD_A / VSS_A` (analog core) and `VDD_D / VSS_D` (SPI/readout digital) star-joined or isolated by DNW + dual guard rings.
- **Top-Level Macro Pinout (24 external macro pins):**
  - Power (4): `vdda`, `vssa`, `vddd`, `vssd`
  - Analog bias & control (4): `vbias_ext` (optional override/probe), `vk`, `rst`, `rstb`
  - Analog test/observation (4): `ref_ip`, `ref_in`, `mon_p`, `mon_n` (buffered or selectable monitor; zero unrouted/dangling internal pins)
  - Digital SPI & readout (8): `sclk`, `mosi`, `miso`, `cs_n`, `spi_rst_n`, `sample_clk`, `par_load`, `shil_en`
  - Reserved/spare (4): `ref_qp_mon`, `ref_qn_mon`, `shil_mon`, `vdd_sense` (or explicitly documented NC list = empty!)
- **112-Bit Non-Inverting Serial Config Map (`cfg[0..111]`, committed atomically on `cs_n` rising edge):**
  - `cfg[0..83]`: `42` King's-graph edges × 2 bits (`cfg[2k] = en_pos[k]`, `cfg[2k+1] = en_neg[k]`). Legal codes: `00 = OFF`, `10 = +1 (sync)`, `01 = -1 (anti-sync)`; `11` is **illegal** (prohibited by SPI protocol; safe non-destructive current bounded `< 100 µA`).
  - `cfg[84..87]`: 4-bit binary physical `REF` MIM trim code (`trim[0..3]`).
  - `cfg[88..91]`: 4 quadrant SHIL enables (`q_en[0..3]`).
  - `cfg[92..111]`: Spare / mode control bits (cleanly terminated or tied to documented spare pins; zero floating gates!).

## 3. Frozen Electrical, Leakage, Stress & Power Limits
- **Edge Coupler (`tile_edge_cell_v2`):**
  - Genuine analog `vk` tail bias (`0.60–0.85 V` nominal `0.72 V`) gated by stacked series `en_pos/en_neg` switches.
  - A/B port flat-PEX capacitance symmetry: `|C_A - C_B| ≤ 3%`, P/N symmetry `≤ 2%`.
  - `dummy_load_cell_v2` matches both A and B ports within `|Δf| ≤ 0.5%`.
  - **OFF Leakage (`code = 00`, `en_pos = en_neg = 0`, `TT 27 °C`, in-range bias `0.9 V` CM and `1.4/0.4 V` diff):** Target `< 1 pA` per tail; if stacked `sky130_fd_pr__nfet_01v8` physical subthreshold floor exceeds `1 pA`, must achieve `< 20 pA` total per edge (requires explicit mutual signoff with Codex before Gate 5!).
- **Phase Sampler (`phase_sense_dff_v2`):** True **rising-edge master-slave DFF** (non-transparent after rising `sample_clk`), identical pin order in GDS & LVS ref (`ip in clk vbias q qn vdd vss`), setup + hold aperture characterized across `TT/SS/FF × -40/27/85 °C`.
- **SPI & Readout (`spi_config_112b_v2`, `readout_sr_16b_v2`):**
  - Non-inverting `cfg[0..111]` exported as real macro ports; active clock/reset buffer tree; `10 MHz` walking 1s/0s + atomic commit + parallel snapshot capture + serial `miso` shift-out across slow/fast extremes.
- **Terminal Stress & Power/IR Limits:**
  - All transistor terminal voltages within SKY130A safe operating bounds (`[-0.30 V, +1.95 V]` transient peaks).
  - Total chip average power `≤ 6.0 mW` (`≤ 3.3 mA @ 1.8 V`) across PVT.
  - Worst-case M5/M4 supply IR drop `≤ 10 mV` (`< 0.6% VDD`); wire/via current density `< 20%` of SKY130A EM limits.

## 4. Frozen System Acceptance Criteria (Gate 7)
- **Benchmarks:** Max-Cut cues `13` and `31` (optimum `30/30`), using real `rst_pi2` release, physical switched-MIM `REF` trim, internal open-loop SHIL (`ps_det2f` + `4× ps_quad_buf`), and clocked `phase_sense_dff_v2` + `readout_sr_16b_v2` serial readout.
- **Pass Criteria:**
  - `16/16` oscillators within **`±3%` of `f_REF`** (FFT fundamental cross-checked against unwrapped phase), **zero phase slips**, and **`10` consecutive identical valid serial readout words scoring `30/30`** after the acquisition deadline.
  - Matrix: **`TT / SS / FF × -40 / 27 / 85 °C × 1.71 / 1.80 / 1.89 V`** + **`20` predetermined `tt_mm` seeds (`1..20`)** at nominal `TT 27 °C, 1.8 V`, using ONE documented silicon-executable trim procedure.
- **Physical Signoff (Gates 3–4):**
  - Fresh `gds read` **Magic `drc(full)` = `0`**, **KLayout `sky130A_mr.drc` = `0`**, **`check_antenna.py` = `0`**, **`check_density.py` pass** (after `generate_fill.py` if needed), and **hierarchical + geometry-flattened Netgen LVS = `Circuits match uniquely`** on BOTH `target_tile2x2_v2.gds` AND `kuramoto_chip4x4_top.gds`!
