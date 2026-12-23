# Wave 2 Agent W3 (`w3-gds-mim-ring`) — Tapeout-Grade SKY130A GDS Signoff Report
## `mim_delay_cell.gds` + `mim_ring_osc4.gds` (AC-MIM SHIL, real `sky130_fd_pr__cap_mim_m3_1`)

Working directory: `/tmp/swarm_w2/w3` (never touched `/home/lazybanana/github/kuramoto-sky130`).
Toolchain: `PDK_ROOT=/home/lazybanana/.volare` (sky130A), `/home/lazybanana/.local/bin/magic` (8.3.710),
`/home/lazybanana/.local/bin/netgen` (1.5.335, `sky130A_setup.tcl`), `ngspice` via `/tmp/swarm_w2/bin/ngspice`
(1 at a time, sequentially), `klayout` (python `klayout.db`/`lay` for geometry debug).

## 1. What was built

- **`mim_delay_cell` (12.0 × 20.0 µm drawn, 12.0 × 19.8 µm active):** proven v0.2 `diff_delay_cell`
  FET geometry kept verbatim (8-finger PMOS strip with ≥2.0 µm N-well enclosure, 10-finger 1D
  common-centroid NMOS pair, 6-finger `Xtail`), `Xshil` FET strip **removed**, replaced by a real
  SKY130A **`sky130_fd_pr__cap_mim_m3_1` `w=2.0 l=6.0`** (~24 fF, `2 fF/µm² × 12 µm²`).
  MIM footprint 4.16 × 6.40 µm placed low (lower-left 3.92, 2.80 → 2.60..9.00 global after
  0.2 µm getcell shift compensation); bottom `m3` plate → stacked `via1+via2` at (7.00, 5.10)
  to `m1` tail trunk; top `m4` plate → vertical `m4` stub (x 4.92..5.32) to `shil_in` `m4` rail
  (0..12, 18.60..19.00). Old `vshil` `m2` bus removed; 8 pins:
  `inp inn outp outn vbias shil_in vdd vss`.
- **`mim_ring_osc4` (58.0 × 20.0 µm drawn, 58.0 × 19.8 µm active):** 4× `mim_delay_cell` abutted
  at x=0,12,24,36 (origin-compensated `box 0.2 µm` to cancel Magic getcell bbox shift) + 1×
  `rst_pi2_cell` (verbatim rebuild, 10×10) at origin (48, 5.0). **All 8 differential links on
  `m3` horizontals (y 15.00/15.75/16.50/17.25/18.00) with `m4` verticals** (stacked `via2+via3`
  at sources + `via3` at track junctions + 0.54 µm `m3` pads for `met3.6` area) so `m3` verticals
  never cross `m3` horizontals same-layer and `m4` verticals never cross the `m4` `shil_in`
  stubs/rail same-layer (the failure mode of the first all-`m3` attempt: 58 DRC + ports-shorted).
  `shil_in` `m4` rail made continuous top-level 0..58 (overlaps subcell rails, same net).
  Reset taps: `ip` (`m3` y 17.25) → `Xrst.ip` via `m4` drop at x 48.40; `in` (`m3` y 18.00) →
  `Xrst.in` via `m4` drop at x 54.90 (both with `m3` pads + stacked vias). Power bridges overlap
  shifted subcell rails (same nets). 12 pins:
  `ip in qp qn vbias shil_in ref_qp ref_qn rst rstb vdd vss`.

MIM discipline was verified first on a standalone `mim_probe` cell (`w=2 l=6` → bbox
4.16 × 6.40 µm, DRC 0, extracted `X0 c1 m3 sky130_fd_pr__cap_mim_m3_1 l=6 w=2`,
`C0 1.537 fF` fringe + PDK model `24 fF`).

## 2. Exact reproduction commands

```bash
cd /tmp/swarm_w2/w3/out
PDK_ROOT=/home/lazybanana/.volare /home/lazybanana/.local/bin/magic \
  -dnull -noconsole \
  -rcfile /home/lazybanana/.volare/sky130A/libs.tech/magic/sky130A.magicrc \
  build_mim_ring.tcl   # builds mim_delay_cell + rst_pi2_cell + mim_ring_osc4, DRC+extract+PEX+GDS

# Fresh-GDS re-read + DRC + hier/flat LVS + flat PEX (used for signoff + sim):
PDK_ROOT=/home/lazybanana/.volare /home/lazybanana/.local/bin/magic \
  -dnull -noconsole \
  -rcfile /home/lazybanana/.volare/sky130A/libs.tech/magic/sky130A.magicrc \
  verify_fresh.tcl     # (kept as method; files below are its outputs)

# LVS (hierarchical and geometry-flattened, both must match uniquely):
/home/lazybanana/.local/bin/netgen -batch lvs \
  "mim_delay_cell_lvs.spice mim_delay_cell" \
  "ref_mim_ring_lvs.spice mim_delay_cell" \
  /home/lazybanana/.volare/volare/sky130/versions/c6d73a35f524070e85faff4a6a9eef49553ebc2b/sky130A/libs.tech/netgen/sky130A_setup.tcl
/home/lazybanana/.local/bin/netgen -batch lvs \
  "mim_ring_osc4_lvs.spice mim_ring_osc4" \
  "ref_mim_ring_lvs.spice mim_ring_osc4" \
  .../sky130A_setup.tcl
# flat: replace *_lvs.spice with *_flat_lvs.spice and cell *_flat (same setup)

# PEX transient (1 ngspice at a time, sequentially):
/tmp/swarm_w2/bin/ngspice -b tb_mim_ring_pex.spice     -o sim_TT.log   # TT 27C
/tmp/swarm_w2/bin/ngspice -b tb_mim_ring_pex_M40.spice -o sim_M40.log  # TT -40C
/tmp/swarm_w2/bin/ngspice -b tb_mim_ring_pex_85.spice  -o sim_85.log   # TT 85C
/tmp/swarm_w2/bin/ngspice -b tb_free.spice -o sim_free.log            # free f0 ref (no AC)
```

Reference netlist: `out/ref_mim_ring_lvs.spice` (also copied to `/tmp/swarm_w2/w3/ref_mim_ring_lvs.spice`);
`Xshilcap shil_in tail sky130_fd_pr__cap_mim_m3_1 w=2 l=6`, dummies `Xds_*` removed with the FET strip.
Build script: `out/build_mim_ring.tcl`. Testbenches: `out/tb_mim_ring_pex.spice` (TT master,
55.9356 MHz 0.5 Vpk, 1000 ns) + `tb_mim_ring_pex_M40.spice` / `tb_mim_ring_pex_85.spice`
(same drive, `.temp -40/85`).

## 3. GDS hashes + bounding boxes

| File | SHA-256 | klayout bbox (dbu 1 nm) | Size |
|---|---|---|---|
| `out/mim_delay_cell.gds` | `4420c7addbbe8591756b60968b5241b9fefa46dd8dbf2dd564040f81dfba1736` | (0,200;12000,20000) | 12.000 × 19.800 µm active (12.0×20.0 drawn) |
| `out/mim_ring_osc4.gds` | `546aa9cd031ab670a2bc3368bd4f56204e91ebd4134e9b623b071fe0015197cd` | (0,200;58000,20000) | 58.000 × 19.800 µm active (58.0×20.0 drawn) |
| `out/rst_pi2_cell.gds` (helper) | (rebuild, verbatim) | 10×10 | — |

## 4. DRC (fresh `gds read`, `drc style drc(full)`)

| Cell | Errors | Notes |
|---|---|---|
| `mim_delay_cell` (fresh GDS) | **0** | MIM standalone probe also 0; `capm/mim` rules pass |
| `mim_ring_osc4` (fresh GDS) | **0** | required placement fix: `box 0.2 µm` in Y (getcell aligns bbox, not origin; without it subcell rails shift −0.2 µm → `met4.2` 0.225 µm gap + `met3.6` area fails + via miss by 0.2 µm) |
| `rst_pi2_cell` (fresh) | **0** | verbatim rebuild |

First ring attempt (all-`m3` horizontals+verticals, tracks above MIM) gave 58 DRC
(`met4.2` 14×, `met3.6` 54×) + `Ports qn/qp/in/ip shorted` (same-layer `m3` vertical/horizontal
crossings). Fixed by `m3`-horiz/`m4`-vert split + `m3` pads + Y-shift fix → 0.

## 5. Netgen LVS (`sky130A_setup.tcl`) — hierarchical AND flattened

| Check | Circuit 1 | Circuit 2 | Result |
|---|---|---|---|
| `mim_delay_cell` hier | 12 dev (6 P+5 N+1 MIM), 9 nets | 12 dev, 9 nets | **Circuits match uniquely** |
| `mim_delay_cell` flat (`_flat_lvs`) | 12 dev, 9 nets | 12 dev, 9 nets | **match uniquely** |
| `mim_ring_osc4` hier | 49 dev (26 P+19 N+4 MIM), 20 nets | 49 dev, 20 nets | **match uniquely** |
| `mim_ring_osc4` flat (`_flat_lvs`) | 49 dev, 20 nets | 49 dev, 20 nets | **match uniquely** |
| `rst_pi2_cell` | 4 dev (2 P+2 N), 8 nets | 4/8 | **match uniquely** |

Extraction order for MIM is `X shil_in tail sky130_fd_pr__cap_mim_m3_1 l=6 w=2`, matching the ref.

## 6. Geometry-flattened PEX audit (`flatten → extract all → ext2spice cthresh 0 rthresh 0`)

PDK MIM model: `sky130_fd_pr__cap_mim_m3_1`: `carea = 2 fF/µm² × w × l` → **`w=2 l=6 → 24 fF per cap`**
(plus ~1.54 fF extracted fringe `C0` on the probe; model `c1` provides the 24 fF).

`mim_delay_cell_flat_pex.spice` (tail net `a_381_1230#`):

| Net | Parasitic Σ (fF, `C` lines only) | + MIM device |
|---|---|---|
| tail (`a_381`) | **8.595** | +24.0 → **~32.6 total** |
| `shil_in` | 3.760 | (other plate of 24 fF) |
| `ip`/`in` | 3.233 / 2.930 | — |
| `outp`/`outn` | 6.128 / 6.202 | — |

`mim_ring_osc4_flat_pex.spice` (143 `C` lines, 4 MIM devices → **96 fF total MIM**):

| Net | Parasitic Σ (fF) | Note |
|---|---|---|
| `shil_in` | **17.537** | + 4×24 fF devices to 4 tails |
| tails `a_381/a_2781/a_5181/a_7581` | 8.570 / 8.549 / 8.549 / 8.568 | each +24 fF → ~32.5 each |
| `ip` | 23.066 | long `m3`/`m4` XO routing |
| `in` | 21.848 | — |
| `qp` | 11.841 | short link |
| `qn` | 15.889 | — |
| `vdd`/`vss` | 91.579 / 116.472 | rails |
| `ref_qp/ref_qn/rst/rstb` | 2.919 / 2.363 / 1.853 / 2.238 | TG |
| extracted MIM lines | `X34/X48/X55/X73 shil_in a_* cap_mim_m3_1 l=6 w=2` | 4× |

## 7. SKY130A BSIM4 flat-PEX transient (TT process, `.temp` corners, 0→1.8 V PWL 20 ns, `rst` release 50 ns)

Free reference (no AC, `shil_in` DC 0.9 V, 500 ns, TT 27 °C, `sim_free.log`):
**28.987 MHz, 90.63°, `v(ip)` 0.678..1.579 V (0.909 Vpk single), 43.72 µW** — clean quadrature baseline.

Driven (SINE 0.9 ± 0.5 V, 1000 ns, measure 700..950 ns, `drive 55.9356 MHz`
= 2× pulled-TT, closest to lock; `sim_TT/M40/85.log`):

| Corner (TT proc) | Drive (MHz) | `v(ip)/v(in)` @49 ns (reset) | f (MHz) | per (ns) | I/Q (°) | Vdpp diff (V) | P (µW) | Lock err vs drive/2 |
|---|---|---|---|---|---|---|---|---|
| 27 °C | 55.9356 | 1.409 / 0.421 (ref 1.4/0.4 ✓) | **28.146** | 35.529 | **83.998** | 1.709 | 43.689 | **+0.64 %** |
| −40 °C | 55.9356 | 1.410 / 0.411 ✓ | 14.713 | 67.967 | 90.095 | 1.801 | 25.204 | far (free-run, no lock) |
| 85 °C | 55.9356 | 1.407 / 0.432 ✓ | 35.053 | 28.528 | 107.695 | 1.702 | 57.994 | far (beating, no lock) |

Sweeps at TT (all 0.5 Vpk unless noted, 700..950 ns): 57.97472 MHz (2× free) → 27.968 MHz,
86.52°, 1.715 V, 43.61 µW (−3.5 %); 56.24 MHz → 28.450 MHz, 125.09° (beating);
0.9 Vpk @57.97 MHz → 28.045 MHz, 40.90° (overdrive). −40 °C retuned 29.42608 MHz
(2× 14.713) → 17.143 MHz, 99.72°, 1.757 V, 25.18 µW (pulled up, not locked).

## 8. Honest limits (Codex audit)

- **Injection is pulling, not hard lock.** Best TT point is 0.64 % from `drive/2` with 84.0°
  (1° below the 85° Panel-A threshold; likely beating/measurement, still quadrature vs 0/180°).
  Exact `drive/2` + stable 90° was not achieved in 1000 ns with 0.5 Vpk; 0.9 Vpk destroys
  quadrature (40.9°). Do not claim binary SHIL lock.
- **Fixed drive cannot track temp.** Fixed `Vbias`=0.72 V gives huge tempco with this PEX:
  14.71 (−40 °C) → 28.15 (27 °C) → 35.05 MHz (85 °C); fixed 55.94 MHz drive is far off at
  −40/85 °C (free-run/beating, 90.1° at −40 °C is clean free oscillation, 107.7° at 85 °C is
  beating). Per-temp drive retune (−40 °C 29.43 MHz → 17.14 MHz, 99.7°) still pulls, not locks.
  Production needs bias compensation and per-corner drive calibration (not done).
- **Reset release verified, not skew-qualified.** `rst`/`rstb` forces `ip/in` to `ref_qp/ref_qn`
  at 49 ns within 9–21 mV at all corners and oscillation builds after 50 ns, but reset
  aperture/skew and `ref` buffer impedance were not characterized.
- **PEX is TT-models + `.temp`, no mismatch/corners.** Only TT `.lib` with `.temp −40/27/85`;
  no SS/FF, no `tt_mm` mismatch, no Monte Carlo, no IR-drop on `vbias`/`shil_in` rails.
- **GDS bbox is 19.8 µm active, not 20.0.** Drawn 12×20 / 58×20; shapes span y 0.2..19.0
  (rails) so klayout reports 12.0×19.8 / 58.0×19.8. Top edge 19.0..20.0 is empty by design
  (keeps `m3` tracks ≥0.44 µm from `shil_in` rail for `met3.2/met4.2` + `capm.11` 1.34 µm to MIM).
- **No antenna/fill/LV/ESD checks.** Only `drc(full)` + LVS + PEX + functional transient.
  Fill, antenna, EM, EOS/ESD, and padframe integration are out of scope.
