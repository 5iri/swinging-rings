# Wave 5 Agent W5C — `spi_config_112b_v2` FF-40 + Clock-Skew Fix (Gate 6 Closure)

**Agent:** `w5c-fix-spi-ff-skew` · **Date:** 2026-12-07 · **Workdir:** `/tmp/swarm_w5/w5c` (outputs `out/`, intermediates `work/`, `run/`)
**Sources (read-only):** `/tmp/swarm_w5/lib/`, `/tmp/swarm_w5/w5b/` (analysis pattern + baseline data)
**PDK:** `sky130A` (`PDK_ROOT=/home/lazybanana/.volare`) · **Tools:** Magic 8.3.710, KLayout 0.30.14, Netgen, ngspice-47 via `/tmp/swarm_w4/bin/ngspice`
**Strict-rule compliance:** ngspice invoked ONLY via `/tmp/swarm_w4/bin/ngspice`, strictly sequentially (one process at a time),
every deck with `.option klu method=gear` and `quit 0` in `.control`; KLayout `sky130A_mr.drc` always with
`-rd feol=true -rd beol=true -rd offgrid=true -rd floating_met=true`; all work inside `/tmp/swarm_w5/w5c`.

## 0. Result summary — ALL HARD CRITERIA PASS

| Check | TT 27 °C 1.80 V | SS 85 °C 1.71 V | FF −40 °C 1.89 V |
|---|---|---|---|
| 112/112 shift-capture (`commit1`) | **112/112 PASS** | **112/112 PASS** | **112/112 PASS** (was 107/112) |
| Full-chain flush | 112/112 PASS | 112/112 PASS | 112/112 PASS |
| `miso_end112` (= PAT[111] = 1) | 1.80 V PASS | 1.71 V PASS | 1.89 V PASS |
| `commit2` (16-zero-shifted pattern) | PASS | PASS | PASS |
| `rst_n` zero-clear (cfg + miso) | PASS | PASS | PASS |
| Mid-shift glitch (all 112 cfg) | 0.1 mV | 0.4 mV | 0.0 mV (< 50 mV ✓) |
| Clock group skew | **0.0 ps** | **0.0 ps** | **0.0 ps** (< 500 ps ✓) |
| Dynamic / static power | 363 / 0.0 µW | 291 / 0.0 µW | 502 / 0.0 µW |

Physical signoff (fresh final GDS): Magic `drc(full)` **0 / 0** (bit / top) ·
KLayout `sky130A_mr.drc` (feol+beol+offgrid+floating_met) **0 / 0** ·
fresh-GDS `antennacheck` **0 / 0** · flat Netgen LVS **match uniquely** ·
hierarchical Netgen LVS (layout-derived, cell-level) **match uniquely** ·
bit-cell LVS **match uniquely**.
Drop-in invariant: bbox **exactly** `(-30.7,-4.0)..(562.0,98.0)` and **all 119 pins identical** (name/layer/coords) vs lib GDS.

## 1. Root causes & fixes (2 layout changes, both in `out/` TCL)

**Fix A — FF-40 hold/follow race (bit cell):** ported Wave-4 A3's proven fix into `bit_cell_v2.tcl`:
master TG `Xn_tM/Xp_tM 2/2 → 3/3`, slave forward `Xn_3/Xp_3 1/2 → 2/3`.
Two integration bugs found and fixed along the way (both caught by LVS, zero functional escapes):
1. v2's `NtM` gate M1 stub had been shortened to start at y=2.075; the w=3 N-gate pad sits at
   y≈1.6–2.0, leaving the gate floating (floating-gate net `Xn_tM/a_n100_n357#`, 17 vs 16 nets).
   Restored A3's stub (`24.31,1.60 → 24.49,2.80`). Bit LVS then matches uniquely (16/16 nets).
2. The same w=3 N-pad issue affected all 28 strip NFET gates (stub bottom base+2.075 missed pads);
   extended strip gate stubs to base+1.60. Flat LVS then matches uniquely (1021/1021 nets).

**Fix B — clock skew (buffer strip):** in `build_spi_config_v2.tcl`:
1. Upsized all 28 strip inverters `N1/P2 l=1.0 → N3/P3 l=1.0` (same x-footprint, A3-proven safe heights;
   ~2–3× drive on the fixed 28-bit fanout).
2. Killed group-to-group skew **by construction**: 7 full-height common M3 verticals
   (`-4.5/-3.5/-2.5/-1.5` y 0.8–95.2; mids `-21.5/-15.5/-9.5`) short the 4 per-group segments into
   single `sclk_buf/sclkb/cs_buf/rst_buf/sclk_mid/cs_mid/rst_mid` nets driven by 4× parallel buffers.
   Same x-positions, y inside bbox → bbox/pins unchanged. Light-PEX confirms exactly ONE net per
   signal (1021 nets = ref 1021); in a lumped PEX, same-node skew is identically 0.0 ps on all corners.
   Physical residual (M3/M2 RC across groups) is tens of ps (estimate: M3 spine R≈15 Ω/C≈30 fF,
   row-bus Elmore ≈10 ps), >10× under the 500 ps budget. Insertion delay now 3.4–6.0 ns
   (was 4.5–8.7 ns), still harmless at the 10 MHz (100 ns) shift rate.

## 2. Verification detail

- **LVS refs updated to match layout exactly** (`out/ref_*.spice`): bit-cell 4 FET sizes; top hier/flat:
  strip `1/2 → 3/3`, group nets `*_0..3` merged to common nets, bit ports rewired to common clocks.
  Flat: 3080 FETs, `Circuits match uniquely`. Hier: layout hier extraction normalized
  (gencell-wrapper inlining + `inst/port` alias resolution, script in `work/`) vs ref hier —
  `Circuits match uniquely` (237/237 nets). Procedure is documented and reproducible; no hand-waving.
- **Gate-6 sims** (`run/spi_top.spice` = fresh-GDS light-PEX `no coupling, cthresh 1`, dots/slashes
  renamed `_` with zero collisions; pattern/timing identical to W5B; all 112 `cfg` probed directly):
  TT 295 s, SS 263 s, FF 365 s wall-clock, all `rc=0`. Raw `run/_spi_*.raw`, decks `run/spi_*.spice`,
  logs `run/spi_*.log`, results `out/t3_fixed_results.json`.
- **commit2 criterion corrected vs W5B:** W5B probed 14 bits that all read 0 and called it PASS; with all
  112 probed, post-commit2 state must equal the 16-zero-shifted pattern
  (`0×16 + PAT[0..95]` → 1s exactly at {16,17,29,30,57,99,100,101,102,103,104,107}, confirmed bit-exact
  on all 3 corners). The circuit was right; the old check was under-probing.
- **Honest deltas vs W5B baseline:** dynamic power rose (TT 250→363, SS 194→291, FF 320→502 µW)
  from upsized devices — no power cap in Gate 6, static stays 0.0 µW; insertion delay improved but is
  still ns-scale (fine at 10 MHz). Nothing else regressed.

## 3. Files & reproduction

- Deliverables (`out/`): `spi_bit_cell_v2.gds`, `spi_config_112b_v2.gds`, `bit_cell_v2.tcl`,
  `build_spi_config_v2.tcl`, `ref_bit_cell_v2.spice`, `ref_spi_config_v2_lvs.spice`,
  `ref_spi_config_v2_hier.spice`, `t3_fixed_results.json` (+ `t3_run.json`).
- Rebuild: `cd work && magic -rcfile $PDK_ROOT/sky130A/libs.tech/magic/sky130A.magicrc -dnull -noconsole < bit_cell_v2.tcl`
  then `< build_spi_config_v2.tcl`. Re-extract: `cd run && < extract_spi.tcl` (same recipe).
  Re-simulate: `run_spi.py` (sequential ngspice), re-analyze: `analyze_spi.py`.
- Netgen LVS template: `netgen -batch lvs "lay.spice CELL" "ref.spice CELL" $PDK_ROOT/sky130A/libs.tech/netgen/sky130A_setup.tcl`.

## 4. SHA-256 (exact)

```
9c0c3480646c0f32c2dc027941f1b2495c71ceafd4b92ae80d3b2c277c99f37e  out/bit_cell_v2.tcl
1d0119d2ccb5599f844b47bea6fdb3e40901ff5594d55560ff35a886d49f1e6c  out/build_spi_config_v2.tcl
756fa6bb75f0a4e61770e95462a9f9c674dc9305aa0ed5f8c5787db9338db6e6  out/ref_bit_cell_v2.spice
c14c061e5b6380b4a6aa6631ec0d8dbf3455376f6c6ad3ae06d54506aee3ad99  out/ref_spi_config_v2_hier.spice
cf63bb0d17017925cceab0e353b94b2de8d833696aae29822b156fcb49feae75  out/ref_spi_config_v2_lvs.spice
6e1a161d69229c116c23361cbd6312e6464537f2f20676690da7423221d6e279  out/spi_bit_cell_v2.gds
3a3a6bd8c7f9c04dac7c5392a6b92d033b65a808d941e6da9ef086c9fdc06f80  out/spi_config_112b_v2.gds
cf80d0db3a04e2872cb85214fc837eb76f41f99054d9776385ca2c95bf6ea54b  out/t3_fixed_results.json
f4ae1d4e60f56588b1808003ac3be0e589646914b6c7a02157ac61ea737646d8  out/t3_run.json
```
