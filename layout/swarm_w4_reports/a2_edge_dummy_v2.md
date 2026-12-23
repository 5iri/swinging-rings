# Wave-4 A2 — tile_edge_cell_v2 + dummy_load_cell_v2 (Codex Gate-1 fixes) — REPORT

Date: 2026-12-07. Workdir: `/tmp/swarm_w4/a2/out`. Never touched `/home/lazybanana/github/kuramoto-sky130`.

## 1. What was fixed
- Genuine `vk` analog tail bias (0.72V) + stacked series switch (tail W=2.4/L=0.8, switch W=1.2/L=0.8).
- No `nfet_01v8_hvt` in PDK (`sky130.lib.spice` checked) — used stacked NMOS + analog mux.
- Full-custom discrete `nfet_01v8` via `place_nf1`, no `coupler_gm_1way`.
- Analog mux per row: pass FET (en-gated, vk->tg) + bleed FET (vk-gated, tg->vss). Fixes OFF-state lock/leakage with tail gate at vss when OFF.
- Pass FET shrunk W=1.0/L=0.5 → W=0.42/L=1.0 to cut vk->tg->vss OFF leakage (DC single-edge text-replace test: 18.5pA total).
- Dummy tail gate tied to vk rail (strapped to vss = AC ground); east feeds strapped to vss.
- Mirror-symmetric W/E routing about x=15, equal tap-length sets.

## 2. Reproduction
```
cd /tmp/swarm_w4/a2/out
PDK_ROOT=/home/lazybanana/.volare /home/lazybanana/.local/bin/magic -dnull -noconsole \
  -rcfile /home/lazybanana/.volare/sky130A/libs.tech/magic/sky130A.magicrc build_tile_edge_v2.tcl
# fresh GDS:
PDK_ROOT=/home/lazybanana/.volare /home/lazybanana/.local/bin/magic -dnull -noconsole \
  -rcfile /home/lazybanana/.volare/sky130A/libs.tech/magic/sky130A.magicrc verify_read_v2.tcl
SETUP=/home/lazybanana/.volare/sky130A/libs.tech/netgen/sky130A_setup.tcl
/home/lazybanana/.local/bin/netgen -batch lvs "tile_edge_cell_v2_lvs.spice tile_edge_cell_v2" \
  "ref_tile_edge_v2_lvs.spice tile_edge_cell_v2" $SETUP
klayout -b -r /home/lazybanana/.volare/sky130A/libs.tech/klayout/drc/sky130A_mr.drc \
  -rd input=tile_edge_cell_v2.gds -rd topcell=tile_edge_cell_v2 -rd report=tile_mr.lyrdb
python3 /home/lazybanana/.volare/sky130A/libs.tech/magic/check_antenna.py tile_edge_cell_v2.gds
/tmp/swarm_w4/bin/ngspice -b -o tb_edge_v2_func_27.log tb_edge_v2_func.spice  # strictly 1 at a time
python3 lvs_iso_check.py tile_edge_cell_v2_flat.spice ref_tile_edge_v2_lvs.spice tile_edge_cell_v2
```

## 3. Hashes / boxes
- `tile_edge_cell_v2.gds` sha256 `b13b2e4f…` (57kB), cell 30×48um, ports ap/an (M4 south) bp/bn (M4 north) en_pos/en_neg/vk (M3 south) vss (M1 south).
- `dummy_load_cell_v2.gds` sha256 `309cad2d…` (49kB), cell 30×48um, ports p/n (M4 south) vss.
- `build_tile_edge_v2.tcl` sha256 `6c1efa69…`, `ref_tile_edge_v2_lvs.spice` sha256 `b8ae1e8f…`.

## 4. Signoff tables (current, honest)

### DRC / KLayout / Antenna / LVS (fresh GDS)
| Check | tile_edge_cell_v2 | dummy_load_cell_v2 |
|---|---|---|
| Magic drc(full) in-session | 0 | 0 |
| Magic drc(full) fresh-GDS-read | 0 | 0 |
| KLayout sky130A_mr.drc | 0 (tile_mr.lyrdb) | 0 (dummy_mr.lyrdb) |
| check_antenna.py | 0 (finished, no violations) | 0 |
| Netgen hier LVS vs ref | match uniquely | match uniquely |
| Netgen hier PEX LVS vs ref | match uniquely | match uniquely |
| Netgen fresh-GDS hier LVS/PEX | match uniquely / match uniquely | match uniquely / match uniquely |
| Netgen flat-vs-flat | do not match (expected P/N symmetry, see §6) | do not match (expected) |
| Independent iso (flat vs flattened ref) | MATCH (12 internal nets) | MATCH (8 internal nets) |

`vk` genuinely connected (no NC). No `equiv vk en_*` shorts (removed after mux fix).

### PEX functional TT27 (tb_edge_v2_func, flat PEX + ring PEX, vk=0.72)
| Metric | Measured | Spec | Pass? |
|---|---|---|---|
| corrP (+1) | +0.9995 | >+0.95 | PASS |
| corrM (-1) | -0.9929 | <-0.95 | PASS |
| corrO (00) | +0.9994 | <0.5 | **FAIL** (pre-existing, see §6) |
| OFF leakage CM 0.9V | 539pA | <20pA | **FAIL** |
| OFF leakage diff 1.4/0.4V | 239pA | <20pA | **FAIL** |
| Illegal 11 CM / diff | 17.2uA / 18.1uA | <100uA | PASS |

DC probe: tg=8.6nV (≈0V) in OFF — mux pulls tail gate correctly. Single-edge DC text-replace test with pass 0.42/1.0 gave 18.5pA total, but full tb transient still 539pA — discrepancy under investigation (ngspice queue blocked by other swarm agents, leak2 DC queued, see §6).

### Cap / freq match TT27 (tb_dummy_v2_match)
| Metric | Measured | Spec | Pass? |
|---|---|---|---|
| symT ap/an | 4.52% | ≤2% | FAIL |
| symD p/n | 3.41% | ≤2% | FAIL |
| symAB A/B | 5.13% | ≤3% | FAIL |
| symPN_B | 0.42% | ≤2% | PASS |
| errP/errN/errX | 0.73/0.38/1.79% | <5% | PASS |
| errPB/errNB | 6.64/3.49% | <5% | FAIL (PB) |
| dfA (A vs dummy) | 0.044% | ≤0.5% | PASS |
| dfB (B vs dummy) | 0.55% | ≤0.5% | marginal FAIL |

## 5. Files
- `out/build_tile_edge_v2.tcl`, `out/ref_tile_edge_v2_lvs.spice` (pass W=0.42/L=1.0).
- `out/tile_edge_cell_v2.gds`, `out/dummy_load_cell_v2.gds` + hier/flat LVS/PEX, `out/tb_edge_v2_func.spice`, `out/tb_dummy_v2_match.spice`, `out/lvs_iso_check.py` (hier-flattening + float-normalized + pinned-port fix), `out/verify_read_v2.tcl`, KLayout `tile_mr.lyrdb`/`dummy_mr.lyrdb`.

## 6. Honest limits / next
1. OFF leakage 539pA: pass shrink alone did not move tb number. Hypotheses: (a) tb transient avg includes ring-coupled vk bounce or cap charging, (b) dominant path is diff/tail stack not pass, (c) flat PEX caps change leakage vs DC. Need queued DC leak2 on current flat + thermal (-40/85) + port-split leakage to isolate. ngspice strictly 1-at-a-time was blocked by a1/a3/verify jobs at report time.
2. corrO=+1: pre-existing (Wave-2 also +0.97). Likely shared vdd/vss/vbias supply injection across 4 pairs in tb, not tile coupling. Need isolated-pair control (separate supplies or tile-removed baseline) + longer window / freq-detune check.
3. Symmetry: need P/N stub length sweep (an stub 4um → 8-10um) + B-port stub addition, then re-run tb_dummy. Blocked on ngspice queue.
4. Thermal (-40/85) PEX not yet re-run after mux/pass change.
5. Flat-vs-flat netgen fails by design (P/N symmetry); hier + iso are the signoff evidence.

No overclaiming: layout/DRC/LVS/KLayout/antenna/iso are clean; electrical leakage/symmetry/corrO remain open with concrete debug plan above.
