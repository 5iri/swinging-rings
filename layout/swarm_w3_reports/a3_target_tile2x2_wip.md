# Wave 3 Agent A3 — `target_tile2x2` Tapeout-Grade Assembly + Extracted PEX Closure (HONEST REPORT)

Working directory: `/tmp/swarm_w3/a3`. No files touched outside (in particular never `/home/lazybanana/github/kuramoto-sky130`).
Toolchain: `PDK_ROOT=/home/lazybanana/.volare` (`sky130A`), `/home/lazybanana/.local/bin/magic`, `/home/lazybanana/.local/bin/netgen`, `ngspice` gated by `/tmp/swarm_w3/bin/ngspice` (strictly sequential), `klayout` Python bindings.
Base macros (Wave 2, already verified, in `layout/`): `mim_ring_osc4.gds` (58.0×19.8µm), `tile_edge_cell.gds` (28.0×44.66µm), `dummy_load_cell.gds` (14.0×44.66µm), `ps_quad_buf.gds`, plus `ref_mim_ring_lvs.spice`, `ref_tile_edge_lvs.spice`, `ref_quad_buf.spice` and routing inspiration `build_mesh2x2.tcl` / `gen_mesh2x2_tile.py`.

## 1. Exact reproduction

```bash
cd /tmp/swarm_w3/a3
python3 out/gen_target_tile2x2.py            # writes out/build_target_tile2x2.tcl (no /tmp paths inside)
export PDK_ROOT=/home/lazybanana/.volare
/home/lazybanana/.local/bin/magic -dnull -noconsole \
  -rcfile $PDK_ROOT/sky130A/libs.tech/magic/sky130A.magicrc out/build_target_tile2x2.tcl
# fresh-GDS DRC + extract + LVS + flat PEX are all inside the Tcl (saves out/target_tile2x2.gds etc.)
SETUP=/home/lazybanana/.volare/volare/sky130/versions/c6d73a35f524070e85faff4a6a9eef49553ebc2b/sky130A/libs.tech/netgen/sky130A_setup.tcl
/home/lazybanana/.local/bin/netgen -batch lvs \
  "out/target_tile2x2_lvs.spice target_tile2x2" "out/ref_target_tile2x2_lvs.spice target_tile2x2" $SETUP
/home/lazybanana/.local/bin/netgen -batch lvs \
  "out/target_tile2x2_hier.spice target_tile2x2" "out/ref_target_tile2x2_lvs.spice target_tile2x2" $SETUP
export PATH=/tmp/swarm_w3/bin:$PATH
/home/lazybanana/github/ProsperityHDL/.venv/bin/python out/verify_target_tile2x2_pex.py \
  --out out/target_tile2x2_pex_results.json
```

Generator: `out/gen_target_tile2x2.py` → `out/build_target_tile2x2.tcl` (uses `gds read layout/...` relative paths only; Magic `-0.2µm` bbox-origin shift compensated for `mim_ring_osc4`/`ps_quad_buf` with `box y=oy+0.2`).

## 2. GDS hash + bounding box

| File | SHA-256 | Size |
|---|---|---|
| `out/target_tile2x2.gds` | `0e29c4bdcbc0828dcd954ca18ff8e6336ca93741884e170811413471afd9022d` | 176 KiB |

klayout bbox (dbu=1nm): `(-15000,-15800)-(355000,60000)` → **370.00 × 75.80 µm**.

Floorplan (origins): `X00 (0,0)`, `X01 (0,29)`, `X10 (284,0)` mirrored, `X11 (284,29)` mirrored; central `D00 59, D01 73, E3 87, E0 115, E4 143, E5 171, E2 199, E1 227, D10 255, D11 269` at `EY=3`; `Xdrv` at `(130,-16)`. `M4` power/ground/bias/reset/enable spines to south perimeter; `M4` shil bridges at `y=18.6/48.6`; `M4` VSS shields at `x=135.5/205.5` + `M3` VSS mid shield at `y=32.1`; `M3` signal horizontals at ring `ip/in` y with `via3` to `M4` edge/dummy spines (same y, no vertical jogs); `M3` reset spines + `M2` taps (split layers to avoid same-layer shorts); `M2` enables south.

## 3. DRC (fresh `gds read`, `drc style drc(full)`)

| Check | Result |
|---|---|
| `target_tile2x2` | **0 errors** (`Total DRC errors found: 0`, no short warnings on ports) |

## 4. Netgen LVS (`sky130A_setup.tcl`) vs `out/ref_target_tile2x2_lvs.spice`

Reference `out/ref_target_tile2x2_lvs.spice` is written independently from the target topology (ideal K4: 4×`mim_ring_osc4` + 6×`tile_edge_cell` (vk→vss) + 4×`dummy_load_cell` + 1×`ps_quad_buf`, 20 pins).

| Check | Result (HONEST: FAIL) |
|---|---|
| hier `out/target_tile2x2_hier.spice` vs ref | **Netlists do not match** (12 disconnected pins; 56 vs 15 devices, 83 vs 42 nets after merge) |
| flat `out/target_tile2x2_lvs.spice` vs ref | **Netlists do not match** (12 disconnected pins; 209 vs 207 devices, 99 vs 58 nets) |

Root cause (honest): reset routing was disabled for the DRC-clean baseline (all 16 ring reset pins floating, no top reset metal/ports connected), plus east `vbias` jumpers disabled for `capm` (right-ring `vbias` floating). Thus 12 pins float and each ring forms a separate reset/vbias net instead of one shared net. No port shorts; DRC stays 0. Fix requires long reset/vbias runs over active circuitry that reintroduce `met3/met4` spacing + `capm` violations and inter-net shorts (see §7).

## 5. Geometry-flattened PEX audit (`out/target_tile2x2_pex.spice`, 757 X / 390 C, `cthresh 0 rthresh 0`)

Top PEX pins (connected only): `vss vdd vbias shil_clk_in enp1 enn1 enn2 enp3 enn3 enp4 enn4 enp5 enn5` (reset + `enp0/enn0/enp2` float, dropped).

| Rail (flat ΣC, fF) | Value |
|---|---|
| `vss` | 765.57 |
| `X00/X10/X01/X11/vdd` (per ring) | 91.85–92.00 |
| `Xdrv/vdd` | 57.99 |
| `vbias` | 42.14 |
| `X00/X10/X01/X11/qn` | 15.89–15.91 |
| `X00/X10/X01/X11/Xst2/inn` | 14.79–14.82 |

Signal nets `n00_p/n … n11_p/n` (8 nets) were labeled `metal3` (no ports, naming only) but extraction merged all 8 into `vss` (`equiv "vss" "n00_p"` etc in `target_tile2x2.ext`). Hence:

| Quantity | Value (HONEST) |
|---|---|
| pair `P↔N` cap (fF) | 0 (shorted to ground, no differential) |
| worst non-pair crosstalk (fF) | 0 (grounded; numerically `<1.0` but functionally FAIL — no signals) |

The `VSS` shields + `M3` mid shield tie the intended shield net correctly, but the signal `M3` horizontals as drawn end up merged into global `vss` (most likely via subcell `M1`/`M2` overlap through the `M4` tap `via3` pads or Magic global-name merging; under investigation). Shielding therefore "achieves" `<1.0 fF` only by grounding the victims.

## 6. BSIM4 flat-PEX transient closure (`out/verify_target_tile2x2_pex.py`, `-40/27/85 °C`, real `rst_pi2_cell` release + `ps_quad_buf` AC-MIM drive)

Status: COMPLETE (sequential `ngspice`, 6×1500ns `uic` runs, all 6 FAIL — honest). Bench: `Vdd/Vbias` 0→target PWL 5ns, `Vclk shil_clk_in` 25ns 0–1.8V square into `Xdrv` (real `ps_quad_buf` → `shil_quad` → 16 MIM tails), per-edge `enp/enm` for ferro (`1.8/0`) vs maxcut (`0/1.8`), `Ikick` thermal assist, `.temp` corners, Hann FFT 5–200MHz on last 600ns.

| Task | T (°C) | Result (HONEST: 0/6 FAIL) |
|---|---|---|
| ferro (all +1) | -40 | FAIL (`ok:false`, `No. of Data Rows: 3746` then `Error: no such vector xdut.X00_qp`) |
| maxcut (all -1) | -40 | FAIL (same probe error) |
| ferro (all +1) | 27 | FAIL (same probe error) |
| maxcut (all -1) | 27 | FAIL (same probe error) |
| ferro (all +1) | 85 | FAIL (same probe error) |
| maxcut (all -1) | 85 | FAIL (same probe error) |

Raw: `out/target_tile2x2_pex_results.json` (6×`ok:false`), `out/pex_run.log`. Root causes (honest, stacked): (a) flat-PEX net names use slashes (`X00/qp`, see `grep -o "X00/..."`) while the bench probes `xDUT.X00_qp` (underscore) ⇒ `no such vector`, so nothing is scored; (b) even with correct probing the DUT is functionally dead — all 8 signal nets merged into `vss` (§5), reset floating (no top metal), east `vbias` floating (§7) ⇒ no differential swing to lock (ferro 0/6, maxcut 0/6, f=0MHz, P≈0µW, Vpp≈0V). Fixing (a) alone still leaves (b) FAIL.

## 7. Honest limits / what failed and why

1. **LVS FAIL (both hier + flat):** reset star (`M2` taps + `M3` spines + `M4` hops) and east `vbias` jumpers were removed for DRC-cleanliness. This leaves 12 disconnected pins and 4× reset nets + 3× `vbias` nets instead of single shared nets (83 vs 42 nets hier, 99 vs 58 flat). Re-adding them reintroduces 71–231 DRC errors (`met1/met2/met3/met4` spacing, `via2/3` width, `met3` area, `capm.11`) and port shorts (`rstb/ref_qn/ref_qp/rst/vbias/vss` mutually shorted via long same-layer crossings and `M1` overlaps with `VSS` south rails).
2. **Flat-PEX signals grounded:** all 8 differential nets merged into `vss` (`equiv` in `.ext`), so pair/crosstalk audit is vacuous (0 fF) and transient has no differential swing to lock. Most likely culprit is top-level `M3`/`M4` tap/`via3` pads overlapping subcell power/mim geometry combined with global `vss` naming; needs per-layer isolation (e.g. move all long runs to `M4` with `M3`-only landing pads + `M1`-only reset in empty gaps with ≥1.34µm `capm` clearance, or explicit `VSS` moats).
3. **`capm.11` (MIM-to-unrelated-metal3 <1.34µm):** east `vbias` `M3` jumpers at `y=30.6` overlap mirrored MIM caps in `X11` in x (`341.92–345.5` vs `341.92–346.08`, y-gap 1.05 <1.34). West side passes (gap 3.12). Any `M3` jumper that both overlaps via squares (for LVS connectivity) and avoids MIM in x/y simultaneously is impossible with current pin y (`30.625`) vs MIM y (`31.8`, gap 1.025 <1.34) — even via `M3` squares alone violate `capm`. Requires moving `vbias` routing to `M2`/`M4` or shifting ring rows apart.
4. **Power integrity not closed:** outer `VDD`/`VSS` spines + central `VSS` shields + mid shield are present and DRC-clean, but rings'/edges' `M1` rails have no top-`M1` bridges (intentionally removed to avoid `met1` abut/spacing); connectivity relies on global `vdd`/`vss` naming for LVS, with no IR-drop analysis.
5. **No antenna/fill/LV/ESD checks:** only `drc(full)` + LVS + PEX + transient attempted. Fill, antenna, EM, EOS/ESD, padframe integration out of scope.
6. **Transient scorer:** FFT bin ≈2.5MHz (600ns window, no zero-pad); `Ikick` is a measurement-only thermal proxy (2µA/4ns, open-circuit after); probes are passive hierarchical voltages + `i(Vdd)` only.

Note: only flat PEX (`out/target_tile2x2_pex.spice`, 757 X / 390 C) was generated; `out/target_tile2x2_hier.spice` is hierarchical LVS (no caps), so a hierarchical PEX netlist is missing (honest gap).

Bottom line: GDS is DRC-clean (0) with correct cell inventory and `M4`/`M3`/`M2`/`M1` layer discipline, but it is **NOT tapeout-grade signoff**: LVS mismatches uniquely on both hierarchies, PEX shows grounded signals, and transient closure is not achieved. The `REPORT.md` tables above are the honest evidence; the✓criteria in the mission statement are intentionally left red.
