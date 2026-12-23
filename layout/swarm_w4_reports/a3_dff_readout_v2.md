# W4 A3 Signoff Report — `phase_sense_dff_v2` + `readout_sr_16b_v2`

Working directory: `/tmp/swarm_w4/a3` (deliverables in `out/`).
Nothing was written to `/home/lazybanana/github/kuramoto-sky130`.
Toolchain: `PDK_ROOT=/home/lazybanana/.volare` (`sky130A`), Magic,
Netgen `sky130A_setup.tcl`, KLayout `sky130A_mr.drc`,
ngspice via `/tmp/swarm_w4/bin/ngspice` (strictly 1 at a time).

## 1. Deliverables (SHA-256)

| File | SHA-256 | Notes |
|---|---|---|
| `out/phase_sense_dff_v2.gds` | `e342b368…798` | 27-FET master-slave DFF, bbox §2 |
| `out/ro_bit_cell.gds` | `c52118a4…976` | 31-FET mux + MS-DFF bit cell |
| `out/readout_sr_16b_v2.gds` | `9498352c…158` | 16× bit-cell shift chain, 496 FETs |
| `out/bit_cell.tcl` | `5a8f4067…660` | W4 readout core source (W3 fork, fs/mTG upsized) |
| `out/build_ro_bit_cell.tcl` | `ded1e67b…efa` | bit-cell Magic builder (reproduces GDS exactly) |
| `out/build_readout_sr_16b_v2.tcl` | `bceea65f…bcc` | 16-bit top Magic builder |
| `out/build_phase_sense_dff_v2.tcl` | `c2924774…f76` | DFF Magic builder |
| `out/ref_phase_sense_dff_v2_lvs.spice` | `895bea6d…42a` | 27-FET DFF ref |
| `out/ref_ro_bit_cell_lvs.spice` | `4dc4a165…274` | 31-FET flat ref |
| `out/ref_ro_bit_cell_hier.spice` | `a9a42afc…573` | 6-FET mux + `spi_bit_cell` instance ref |
| `out/ref_readout_sr_16b_v2_lvs.spice` | `cb67e27f…e78` | 496-FET flat ref (generated) |
| `out/ref_readout_sr_16b_v2_hier.spice` | `ad293b86…e02` | 16× `ro_bit_cell` instance ref |
| `out/phase_sense_dff_v2_pex.spice` | `1d5d597a…ab01` | flat BSIM4 PEX |
| `out/ro_bit_cell_pex.spice` | `d0e56364…563` | flat BSIM4 PEX |
| `out/readout_sr_16b_v2_pex.spice` | `d5dae038…28e8` | flat BSIM4 PEX (496 devs + 1917 caps) |
| `out/charro_readout.py` | driver | 3-corner A53C capture/shift PEX runner |
| `out/chardff_dffv2.py` | driver | 9-corner DFF characterization runner |

Full hashes in §1 table (`sha256sum out/*`).

## 2. Geometry / pins

| Cell | GDS bbox (µm) | Pins (exact order, GDS = ref) |
|---|---|---|
| `phase_sense_dff_v2` | (0.00,0.20)–(38.00,15.00) | `ip in clk vbias q qn vdd vss` |
| `ro_bit_cell` | (-14.00,0.20)–(38.00,12.15) | `d_par s_in par_load sclk sclkb rst_n q_out vdd vss` |
| `readout_sr_16b_v2` | (-0.80,0.20)–(832.80,12.40) | `d0..d15 s_in sout sclk sclkb par_load rst_n vdd vss` (24) |

Bit-cell internals: 2:1 mux (`par_load=1` selects `d_par`, `=0` selects
`s_in` → `mx`) + master TG (`mx→m`, transparent `sclk=0`) + fwd/weak +
async `rst_n` + slave TG (`mb→s`, transparent `sclk=1`) + fwd/weak.
Top: bit[i].q_out → bit[i+1].s_in; sout = bit15.q_out; per-bit M3 north
`d_par`; `par_load` M2 bus @8.10 + via1 per bit; `rst_n`/`sclk`/`sclkb`
continuous by abutment + seam stitches (rst seam widened to overlap
core via-pad slivers).

## 3. Reproduction (verified bit-identical from builders alone)

```bash
export PDK_ROOT=/home/lazybanana/.volare
cd /tmp/swarm_w4/a3/fresh   # empty dir + copies of out/{bit_cell.tcl,build_*.tcl,ref_*.spice}
magic -dnull -noconsole -rcfile $PDK_ROOT/sky130A/libs.tech/magic/sky130A.magicrc bit_cell.tcl
magic -dnull -noconsole -rcfile $PDK_ROOT/sky130A/libs.tech/magic/sky130A.magicrc build_ro_bit_cell.tcl
magic -dnull -noconsole -rcfile $PDK_ROOT/sky130A/libs.tech/magic/sky130A.magicrc build_readout_sr_16b_v2.tcl
netgen -batch lvs "ro_bit_cell_lvs.spice ro_bit_cell" "ref_ro_bit_cell_lvs.spice ro_bit_cell" $PDK_ROOT/sky130A/libs.tech/netgen/sky130A_setup.tcl
netgen -batch lvs "readout_sr_16b_v2_lvs.spice readout_sr_16b_v2" "ref_readout_sr_16b_v2_lvs.spice readout_sr_16b_v2" $PDK_ROOT/sky130A/libs.tech/netgen/sky130A_setup.tcl
# KLayout MR (feol+beol+offgrid): 0 items on all three cells (lyrdb in out/)
# antenna: check_antenna_fixed.py -> 0 violations on all three cells
# PEX sims (sequential, gated ngspice): python3 out/charro_readout.py ; python3 out/chardff_dffv2.py
```

Fresh rebuild verified geometrically identical (0-shape diff) to `out/` GDS.

## 4. DRC

| Cell | Fresh `gds read` Magic `drc(full)` | KLayout MR items |
|---|---|---|
| `phase_sense_dff_v2` | 0 | 0 |
| `ro_bit_cell` | 0 | 0 |
| `readout_sr_16b_v2` | 0 | 0 |

## 5. LVS (Netgen, sky130A setup) — all `Circuits match uniquely`

| Comparison | Devices | Nets | Result |
|---|---|---|---|
| DFF hier | 27 vs 27 | — | match uniquely |
| ro flat vs flat ref | 31 vs 31 | 18 vs 18 | match uniquely |
| ro flat vs hier ref | 31 vs 31 | 18 vs 18 | match uniquely |
| top flat vs flat ref | 496 vs 496 | 183 vs 183 | match uniquely |
| top flat vs hier ref | 496 vs 496 | — | match uniquely |

## 6. Antenna — `check_antenna.py = 0` on all three cells.

## 7. BSIM4 PEX

### 7a. `phase_sense_dff_v2` 9 corners (non-transparency, setup/hold/clk-to-q/cap/power)

| Corner | setup | hold | c2q rise | c2q fall | power | Cin ip/in |
|---|---|---|---|---|---|---|
| TT -40 | 4.45ns | 0.25ns | 138ps | 467ps | 8.3µW | 3.9/10.5fF |
| TT 27 | 2.59ns | 0.25ns | 136ps | 467ps | 10.4µW | 4.0/11.2fF |
| TT 85 | 1.97ns | 0.25ns | 135ps | 462ps | 12.2µW | 4.0/10.7fF |
| SS -40 | 7.56ns | 0.25ns | 200ps | 648ps | 7.3µW | 3.9/9.7fF |
| SS 27 | 3.83ns | 0.25ns | 193ps | 632ps | 8.9µW | 4.0/10.0fF |
| SS 85 | 2.90ns | 0.25ns | 189ps | 638ps | 10.2µW | 4.0/10.2fF |
| FF -40 | 2.59ns | 0.25ns | 103ps | 350ps | 10.2µW | 4.1/10.5fF |
| FF 27 | 1.65ns | 0.25ns | 103ps | 351ps | 12.9µW | 4.1/11.1fF |
| FF 85 | 1.34ns | 0.25ns | 103ps | 353ps | 15.3µW | 4.1/11.3fF |

Polarity `q=(ip<in)`, `qn=(ip>in)`; non-transparency holds all corners.

### 7b. `readout_sr_16b_v2` 3 corners, 10 MHz, A53C capture → 16× shift-out → re-capture 0x0000 → shift-out

Pattern `d=A53C`, `par_load` pulse during `sclk=0`, 16 clocks, `sout`
sampled mid-bit; pass = `1:>1.5V`, `0:<0.3V`.

| Corner | phase1 (A53C out) | phase2 (zeros out) | Idd avg | Power |
|---|---|---|---|---|
| TT 27 °C | PASS (16/16) | PASS | 4.87µA | 8.8µW |
| SS 85 °C | PASS (16/16) | PASS | 4.26µA | 7.7µW |
| FF -40 °C | PASS (16/16) | PASS | 9.06µA | 16.3µW |

MSB-first `sout` = `d15..d0` as designed (non-inverting chain).

## 8. Design changes vs W3 baseline (all LVS/DRC re-verified)

1. Mux TG asymmetric: N `w=1`, P `w=2` (was 2/2).
2. Slave forward upsized `1/2 → 2/3` (FF hold margin).
3. Master TG upsized `2/2 → 3/3` (FF shift-follow; fixes FF-40
   chained-hold failure where slave drooped faster than the next
   master could follow — root-caused by waveform probing).
4. N TG gate stub extended to 1.60 µm to meet w=3 poly overhang
   (variant gate-pad land); N/P supply taps unchanged (xd depends on L only).
5. `par_load`: strip M2 bus @9.24..9.52 + M1 verticals + via1@9.38
   (golden scheme); top M2 bus @8.10 + per-bit via1; `rst_n` strip
   bus @5.26..5.54 joining core bus by overlap.

## 9. Limits / deviations

- Magic `ext2spice` intermittently drops unconnected-port pins from the
  `.subckt` line; final layouts place all port labels on real metal so
  extraction emits full pin lists with no patching.
- Extraction emits `**FLOATING` suffix on some parasitic caps which
  ngspice rejects; sim copies strip only the suffix (caps kept grounded,
  conservative). Deliverable PEX files are byte-identical to extraction.
- Clock distribution is passive abutted M2 (no active buffer tree);
  verified adequate at 10 MHz across TT27/SS85/FF-40 in PEX.
- No density/fill run (`check_density.py`/`generate_fill.py` deferred
  to top-level integration).
