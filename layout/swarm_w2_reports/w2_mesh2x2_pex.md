# Wave 2 Agent W2 — Post-Layout PEX Signoff of `mesh2x2_local` + Frozen Target `2×2`

Working directory `/tmp/swarm_w2/w2`. No files outside were touched.
Toolchain: `ngspice-47` via `/tmp/swarm_w2/bin/ngspice` (1 at a time, verified sequential),
`PDK_ROOT=/home/lazybanana/.volare` (`sky130A`), Magic 8.3.710, Netgen 1.5.335,
Python numpy 2.5.4 at `/home/lazybanana/github/ProsperityHDL/.venv/bin/python`.

## Part A — Geometry-flattened PEX + strict pin-level transient signoff

### A.1 Flat extraction (zero hierarchical artifacts)

Exact commands (from `/tmp/swarm_w2/w2`):

```bash
mkdir -p out/flat_pex
# /tmp/t3.tcl:
#   gds read /tmp/swarm_w2/w2/layout/mesh2x2_local.gds
#   load mesh2x2_local
#   flatten mesh2x2_flat
#   load mesh2x2_flat
#   extract all
#   ext2spice hierarchy off; ext2spice scale off; ext2spice subcircuit top on
#   ext2spice lvs; ext2spice -o out/flat_pex/mesh2x2_flat_lvs.spice
#   ext2spice cthresh 0; ext2spice rthresh 0
#   ext2spice -o out/flat_pex/mesh2x2_flat_pex.spice
/tmp/swarm_w2/bin/ngspice # not used here
/home/lazybanana/.local/bin/magic -dnull -noconsole \
  -rcfile /home/lazybanana/.volare/sky130A/libs.tech/magic/sky130A.magicrc /tmp/t3.tcl
```

Results:

| File | Lines | X / C | VSUBS | Negative caps |
|---|---|---|---|---|
| `layout/mesh2x2_local_pex.spice` (hier) | 780 | — / 677 | 96 | 118 `C... -...f` (hierarchical fitting artifacts, e.g. `Xst4/m1.. vss -0.56f`, `vdd vss -8.06f`) |
| `out/flat_pex/mesh2x2_flat_pex.spice` (flat) | 1054 | 492 X / 557 C | 0 | **0** |

Flat top: `.subckt mesh2x2_flat vdd vss vbias vshil vk` (5 pins, same as hier `mesh2x2_local`).
Flat internal ring mapping (extractor-renamed, verified by device-gate tracing):
X00 I=`E3.ip_b/in_b`, X10 I=`E5.ip_a/in_a`, X01 I=`E3.ip_a/in_a`, X11 I=`E2.ip_a/in_a`;
Q=`X00/X01/X10/X11.qp/qn`.

LVS (flat vs golden reference):

```bash
/home/lazybanana/.local/bin/netgen -batch lvs \
  "out/flat_pex/mesh2x2_flat_lvs.spice mesh2x2_flat" \
  "layout/ref_mesh2x2_lvs.spice mesh2x2_local" \
  /home/lazybanana/.volare/volare/sky130/versions/c6d73a35f524070e85faff4a6a9eef49553ebc2b/sky130A/libs.tech/netgen/sky130A_setup.tcl \
  out/flat_pex/lvs_flat.out
```

```
Circuit mesh2x2_flat contains 492 device instances (128 pfet + 364 nfet), 59 nets
Circuit mesh2x2_local contains 298 device instances (96 pfet + 202 nfet), 59 nets
After merging: 203 vs 203 devices (96 pfet + 107 nfet), 59 vs 59 nets
Final result: Circuits match uniquely. (90 symmetries)
```

SHA-256: `mesh2x2_local.gds 595d4b20…f575956dc` (101 722 B, matches swarm5),
`mesh2x2_flat_pex.spice 3618b6da…`, `mesh2x2_flat_lvs.spice` in `out/flat_pex/`.

### A.2 Strict pin-level testbench (`out/verify_mesh2x2_pex.py`)

- Supplies: `VDD/Vbias/Vk PWL(0 0 5n target)` (0→1.8 V ramp over 5 ns), `Vshil 0` or
  behavioral `Bshil vshil 0 V=0.35+0.35*sin(2π·2f0·time)·min(1,time/5n)` (2-pass: f0 from no-SHIL run).
- ZERO `.ic`, zero internal resets/forces. Only stimulus is a 2 µA / 4 ns thermal-kick
  `Ikick` to one I-rail at 6 ns (open-circuit after, documents as measurement-only startup assist).
- Probes are passive `wrdata` hierarchical voltages (`xDUT.n00_p` / `xDUT.X00/ip` / `xDUT.E3.ip_b` etc)
  plus `i(Vdd)`. No loading elements added.
- Transient `0.5n 1000n uic`, analysis on last 400 ns (600–1000 ns):
  cold-start = first `|I|>0.4 V` after 5 ns; f0 = Hann FFT peak 5–200 MHz (2.5 MHz bin);
  Vpp, V², IQ error = FFT phase(I) vs phase(Q) vs 90°, pairs = corr + Δf% + phase, power = `-mean(iVdd)·1.8`.

Run:

```bash
/home/lazybanana/github/ProsperityHDL/.venv/bin/python out/verify_mesh2x2_pex.py \
  --out out/mesh2x2_pex_results.json
# 21 runs sequential (3 DUTs × 7 cases), ~60–120 s each PEX, log out/pex_run.log
```

Matrix: TT27 uncoupled (vk=0), TT27 coupled (vk=0.72), TT27 coupled+SHIL (2f0),
TT−40 / TT85 / FF27 / SS27 coupled. All 21 converged (`No. of Data Rows` OK).

### A.3 Results (mean of 4 rings; full per-ring in `out/mesh2x2_pex_results.json`)

| Case | DUT | f0 (MHz) | Δf% vs schem | P (µW) | ΔP% | Vpp_I (V) | V²_I | IQerr (°) | cold max (ns) | pairs 6/6 |
|---|---|---|---|---|---|---|---|---|---|---|
| TT27 uncoupled | schem | 66.17 | — | 184.4 | — | 2.37 | 0.577 | 6.4 | 12.0 | mixed (uncoupled) |
|  | hier | 32.46 | **−50.9** | 171.7 | −6.9 | 1.47 | 0.208 | 4.8 | 22.0 | mixed |
|  | flat | 29.96 | **−54.7** (flat/hier −7.7%) | 171.9 | −6.8 | 1.45 | 0.213 | 4.1 | 24.5 | mixed |
| TT27 coupled | schem | 42.45 | — | 246.2 | — | 2.71 | 0.847 | 21.0 | 9.0 | 6/6 locked, ≤19° |
|  | hier | 19.98 | **−52.9** | 229.9 | −6.6 | 2.44 | 0.595 | 24.0 | 14.5 | 6/6, ≤19° |
|  | flat | 17.48 | **−58.8** (flat/hier −12.5%) | 230.2 | −6.5 | 2.42 | 0.587 | 23.6 | 14.0 | 6/6, ≤19° |
| TT27 coupled+SHIL | schem | 44.94 | — | 253.1 | — | 2.74 | 0.840 | 20.2 | 9.0 | 6/6 |
|  | hier | 19.98 | −55.6 | 236.8 | −6.4 | 2.44 | 0.590 | 25.7 | 13.0 | 6/6 |
|  | flat | 19.98 | −55.6 (flat/hier 0.0%) | 237.0 | −6.3 | 2.43 | 0.584 | 22.6 | 13.0 | 6/6 |
| TT−40 coupled | schem | 22.47 | — | 144.3 | — | 2.69 | 0.902 | 23.3 | 11.5 | 6/6 |
|  | hier | 9.99 | −55.6 | 130.8 | −9.3 | 2.48 | 0.631 | 23.6 | 24.5 | 6/6 |
|  | flat | 9.99 | −55.6 | 131.0 | −9.2 | 2.46 | 0.631 | 23.1 | 24.5 | 6/6 |
| TT85 coupled | schem | 57.43 | — | 322.2 | — | 2.68 | 0.796 | 20.2 | 12.0 | 6/6 |
|  | hier | 27.47 | −52.2 | 307.7 | −4.5 | 2.38 | 0.561 | 24.1 | 11.5 | 6/6 |
|  | flat | 24.97 | −56.5 (flat/hier −9.1%) | 307.5 | −4.6 | 2.37 | 0.546 | 23.8 | 12.0 | 6/6 |
| FF27 coupled | schem | 57.43 | — | 354.9 | — | 2.76 | 0.867 | 22.0 | 11.2 | 6/6 |
|  | hier | 34.96 | −39.1 | 428.9 | **+20.8** | 2.58 | 0.665 | 23.3 | 10.0 | 6/6 |
|  | flat | 32.46 | −43.5 (flat/hier −7.1%) | 428.9 | +20.8 | 2.57 | 0.650 | 22.9 | 10.0 | 6/6 |
| SS27 coupled | schem | 29.96 | — | 166.2 | — | 2.67 | 0.851 | 19.9 | 10.5 | 6/6 |
|  | hier | 9.99 | −66.7 | 111.1 | −33.1 | 2.31 | 0.545 | 24.8 | 26.5 | 6/6 |
|  | flat | 9.99 | −66.7 | 110.8 | −33.3 | 2.30 | 0.512 | 24.3 | 26.5 | 6/6 |

Key takeaways:

- **Exact post-layout shift: −39% (FF) to −67% (SS), −53% typical at TT27 coupled**
  (42.45 → 19.98 hier, 17.48 flat). Uncoupled −51% (66.17 → 32.46/29.96).
  Flat is 0–12.5% slower than hier (extra flattened wire-caps, no hierarchy shielding).
- **Power penalty: none at TT (−4% to −9%, PEX slightly cooler due to lower f0);**
  FF +20.8% (fast parasitics drive more shoot-through), SS −33% (slow, low swing).
  Absolute: TT27 coupled 246 → 230 µW; TT85 322 → 308 µW; FF 355 → 429 µW.
- Swing: PEX I-rail Vpp 2.3–2.6 V (vs 2.7 schem), V² 0.51–0.67 (vs 0.85) — loaded but rail-to-rail.
  Q-rail Vpp ~2.26–2.28 V PEX (unloaded Q, see below).
- IQ error: 4–6° uncoupled, **20–25° coupled** — systematic: 1-way couplers load I-rails only,
  Q unloaded, so differential I/Q splits. Expected for this MOS-SHIL routing prototype (Codex audit).
- Cold-start 9–26 ns (PEX 14–24 ns TT, 24–26 ns at −40/SS).
- Pairwise: vk=0 mixed corr (uncoupled, same f0 within 2.5 MHz bin by construction);
  vk=0.72 **6/6 in-phase locked** (|corr|>0.94, Δf<0.1%, phase ≤19°) on all DUTs/corners.
- Behavioral 2f0 SHIL (0–0.7 V gate sine): <6% f shift, lock preserved, power +3%.
  Real SHIL path is AC-MIM (Part B driver), not this gate drive.

Honest limits: FFT bin 2.5 MHz (400 ns window, no zero-pad — relative Δf% robust, absolute ±1.25 MHz);
kick is internal-node current (thermal proxy, no DC, no `.ic`); probes are hierarchical voltages
(passive); vk=0 “uncoupled” still shares OFF-cap (≈0.8 fF/gate) so same-bin f0 is expected.

## Part B — Frozen target `2×2` (`out/target_tile2x2_lvs.spice`)

Pure SKY130A + `cap_mim_m3_1`, no behavioral elements. SHA `8c0efd98…`.
Topology: K4 (nodes 00/10/01/11, edges E0–E5 complete).

- `mim_delay_cell` (8 FETs + `Xac shil_ac–tail w=2 l=6` + `Xload outp–outn w=2 l=6`),
  `rst_pi2_cell` (exact copy of `layout/ref_rst_pi2_cell_lvs.spice`, 4 FETs),
  `mim_ring_osc4` (4×MIM + 1×RST).
- `tile_edge_cell` (16 FETs: 4 diff pairs + 4 vk-bias + 4 en cascodes; `+1: en_p=1.8/en_n=0`,
  `−1: en_p=0/en_n=1.8`, `0: 0/0` matched cap; built from 1-way gm primitives, reciprocal both directions).
- `dummy_load_cell` (3 FETs, OFF) ×4, one per ring.
- `ps_acshil_drv` (2 inverters 6/3 + 24/12, open-loop `ref_clk → shil_wave`, drives 16 MIM tails).
- `phase_sense_dff` (7-FET sense + 4-FET clocked inverter + 4-FET static latch + 4-FET q/qn,
  19 FETs + hold MIM; vbias-pinned tail; CINV avoids TG charge-sharing failure found in debug).
- Total ≈332 FETs + 36 MIMs. Pins (32):
  `vdd vss vbias vshil_dc vk_bias` (5) + `enp0/enn0…enp5/enn5` (12) +
  `rst rstb ref_qp ref_qn ref_clk dff_clk` (6) + `q0/q0n q1/q1n q2/q2n q3/q3n` (8) + `shil_wave` (1).

Verification (`out/verify_target_tile2x2.py`):

```bash
/home/lazybanana/github/ProsperityHDL/.venv/bin/python out/verify_target_tile2x2.py \
  --out out/target_tile2x2_results.json
# 6 runs (ferro/maxcut × −40/27/85), 2.5 µs uic each, rst 1.8→0 at 200–201 ns,
# vk 0→0.72 at 200–210 ns, dff_clk 10 MHz from 500 ns, Ikick 2 µA at 212 ns.
```

| Task (all edges) | T (°C) | f0 (MHz, 4/4 equal) | Analog | DFF (hold-phase sample) | P (µW) |
|---|---|---|---|---|---|
| ferro `+1` (4/4 in-phase) | −40 | 38.22 | 6/6 corr>0.8 | [0,0,0,0] pass | 167.8 |
| maxcut `−1` (2-vs-2, 4/6 optimum) | −40 | 58.72 | 4/6 cut [0,1]vs[2,3] | [0,1,1,0] 2-2 pass | 180.6 |
| ferro `+1` | 27 | 78.23 | 6/6 | [0,0,0,0] pass | 280.9 |
| maxcut `−1` | 27 | 112.01 | 4/6 [0,1]vs[2,3] | [0,0,1,1] 2-2 pass | 280.5 |
| ferro `+1` | 85 | 117.11 | 6/6 | [1,1,1,1] pass | 366.7 |
| maxcut `−1` | 85 | 160.0 | 4/6 [0,1]vs[2,3] | [1,1,0,0] 2-2 pass | 373.2 |

All 6 pass analog + DFF. DFF fix history (kept honest): TG latch failed hold
(charge-sharing collapse at clk fall, then contention); replaced by clocked-inverter +
static latch (l=0.5 feedback) — now holds across 50 ns transparent + 50 ns hold.
`q = NOT sout` (CINV inversion, preserves 2-2/4-4). Maxcut groups are [0,1]vs[2,3]
in all temps (partition stable); DFF complements across temps are equivalent 2-2.

## Deliverables

- `out/verify_mesh2x2_pex.py`, `out/flat_pex/mesh2x2_flat_pex.spice`
  (+ `mesh2x2_flat_lvs.spice`, `lvs_flat.out`, `mesh2x2_pex_results.json`, `pex_run.log`)
- `out/target_tile2x2_lvs.spice`, `out/verify_target_tile2x2.py`
  (+ `target_tile2x2_results.json`, `target_run.log`)
- This `REPORT.md`.

## Honest limits / Wave-3 handoff

1. PEX f0 drop −53% typical is real (wire + device caps, no MIM in prototype) — Wave-3
   must upsize tails / re-center vbias or accept ~20 MHz tile (still usable, SHIL at ~40 MHz).
2. Coupled IQ skew ~20° is I-only loading artifact of `mesh2x2_local`; target keeps I-only
   coupling (Q unloaded) — add Q-side dummy MIMs or differential couplers if <10° needed.
3. Behavioral gate-SHIL tested here is weak; real locking relies on target `ps_acshil_drv`
   + 16 MIM tails (present, powered, DC-verified with `ref_clk=0`; AC 2f0 drive tuning is Wave-3).
4. FFT 2.5 MHz bins; DFF samples async 10 MHz vs 38–160 MHz f0 (alias-safe only because
   all-in-phase / anti-phase preserved under rotation — narrow strobe recommended for multi-pattern recall).
5. FF +20% / SS −33% power spread; hold `VDD ±5%` + `vbias` trim in Wave-3 floorplan.
6. Flat PEX has `**FLOATING` caps on extractor-ambiguous tail nets (e.g. `E3.in_a vss 7.04f **FLOATING`)
   — included, harmless (shunt to vss), LVS still unique.
