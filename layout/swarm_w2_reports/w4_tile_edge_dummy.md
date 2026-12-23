# W4 Report — Reciprocal `tile_edge_cell` + Local `dummy_load_cell` (SKY130A Tapeout-Grade GDS)

## 0. Reproduction (exact commands, all run in `/tmp/swarm_w2/w4/out`)

```bash
cd /tmp/swarm_w2/w4/out
# 1) Build + DRC + extract (LVS/PEX/flat) + GDS for both cells:
PDK_ROOT=/home/lazybanana/.volare \
  /home/lazybanana/.local/bin/magic -dnull -noconsole \
  -rcfile /home/lazybanana/.volare/sky130A/libs.tech/magic/sky130A.magicrc \
  build_tile_edge.tcl
# 2) Netgen LVS (hierarchical PEX file AND flat LVS file, both must match):
SETUP=/home/lazybanana/.volare/sky130A/libs.tech/netgen/sky130A_setup.tcl
/home/lazybanana/.local/bin/netgen -batch lvs \
  "tile_edge_cell_lvs.spice tile_edge_cell" "ref_tile_edge_lvs.spice tile_edge_cell" $SETUP
/home/lazybanana/.local/bin/netgen -batch lvs \
  "tile_edge_cell_pex.spice tile_edge_cell" "ref_tile_edge_lvs.spice tile_edge_cell" $SETUP
/home/lazybanana/.local/bin/netgen -batch lvs \
  "dummy_load_cell_lvs.spice dummy_load_cell" "ref_tile_edge_lvs.spice dummy_load_cell" $SETUP
/home/lazybanana/.local/bin/netgen -batch lvs \
  "dummy_load_cell_pex.spice dummy_load_cell" "ref_tile_edge_lvs.spice dummy_load_cell" $SETUP
# 3) Fresh-GDS-readback verification (independent re-read of written GDS):
PDK_ROOT=/home/lazybanana/.volare \
  /home/lazybanana/.local/bin/magic -dnull -noconsole \
  -rcfile /home/lazybanana/.volare/sky130A/libs.tech/magic/sky130A.magicrc \
  verify_read.tcl
/home/lazybanana/.local/bin/netgen -batch lvs \
  "tile_edge_cell_verify.spice tile_edge_cell" "ref_tile_edge_lvs.spice tile_edge_cell" $SETUP
/home/lazybanana/.local/bin/netgen -batch lvs \
  "dummy_load_cell_verify.spice dummy_load_cell" "ref_tile_edge_lvs.spice dummy_load_cell" $SETUP
# 4) SKY130A BSIM4 functional + cap/freq signoff (sequentially, ONE ngspice at a time):
export PATH=/tmp/swarm_w2/bin:$PATH   # gated ngspice wrapper
/tmp/swarm_w2/bin/ngspice -b tb_edge_func.spice   -o tb_edge_func.log
/tmp/swarm_w2/bin/ngspice -b tb_dummy_match.spice -o tb_dummy_match.log
```

Toolchain: `PDK_ROOT=/home/lazybanana/.volare` (sky130A, volare c6d73a35),
Magic 8.3.710, Netgen 1.5.335, ngspice-47, KLayout (geometry audit only).
Model library: `~/.volare/sky130A/libs.tech/ngspice/sky130.lib.spice`, section `tt`,
`.option scale=1u`, `.temp 27`. Ring PEX is the checked-in
`layout/diff_ring_osc4_core_pex.spice` (copied to `out/` verbatim for standalone runs).

## 1. Deliverables & hashes

| File | SHA-256 |
|---|---|
| `out/tile_edge_cell.gds` | `c33e0c2b37b078021b866343658cfe7f7568afd40cf3b1521b15bcd68ba1d096` |
| `out/dummy_load_cell.gds` | `75526231d9abbefdfce04be284c24ba90b4ca39a614adc7735b7c851570188dc` |
| `out/ref_tile_edge_lvs.spice` | `a9faaf7ac84455e3c20c09405221d6b5f4a95d56b24bf453220678691ac07de2` |
| `out/build_tile_edge.tcl` | `1c07b6ba86008bb6141304411088ffe6991710f4c3ed0016d9adf974c6559d85` |
| `out/tb_edge_func.spice` | `c5470bd2a78ebb21ee80f17397914623583e30a11f9b95a6a5c1a19740cd9e8b` |
| `out/tb_dummy_match.spice` | `757ced1e782c12d50dfcfc0d8884b98ea8127c98da9a6e171498295429d3e33b` |

Bounding boxes (GDS top cell): `tile_edge_cell` = **28.00 × 44.66 µm**;
`dummy_load_cell` = **14.00 × 44.66 µm** (half width, same height by routing-match construction).
Flat PEX content: tile = 40 FETs + 48 caps; dummy = 20 FETs + 9 caps.
(`diff_ring_osc4_core_pex.spice` is a verbatim copy of the wave-1 ring PEX used as sim input.)

## 2. What was built (circuit + layout discipline)

- `tile_edge_cell` (`ap an bp bn en_pos en_neg vk vss`): 4× proven v0.2
  abutted dummy-flanked `coupler_gm_1way` (gds-read, unmodified geometry).
  Plus bank (A→B, B→A straight) tail gates ← `en_pos`; minus bank (inputs swapped
  exactly per the XOR-core `-1` convention) tail gates ← `en_neg`. All tails source
  to global VSS; substrate ties only on the global VSS rail (no tap-induced net merges).
  `vk` is a reserved unconnected probe island (documented NC; tail bias = en swing).
- `dummy_load_cell` (`p n vss`): 2× `coupler_gm_1way`, one straight + one swapped,
  giving per-rail 2 gates + 2 drains (same device count as one tile port), tails tied
  to VSS. Diode-connected topology (gate=drain on same rail) was verified by experiment
  to be required for large-signal match (a crossed variant raised df to 66% via
  double-swing Vds; the straight variant below was kept).
- Routing: signal taps M3 (≥0.725 µm pitch), spines M4 (0.4 µm), enables/vk/VSS on M2/M1;
  west pair (ap/an) + east pair (bp/bn) with matching layer treatment; explicit
  P/N-balance stub on `an`, VSS fringe stubs, east load stubs, VSS-tied en-rail
  replicas, M1 VSS shield under the west pair. `getcell` places instances with a
  −0.2 µm bbox-origin shift (Magic aligns bbox, not origin) — compensated (+0.2 µm).

## 3. Signoff tables

### 3a. DRC (`drc style drc(full)`)

| Cell | In-session build | Fresh `gds read` |
|---|---|---|
| `tile_edge_cell` | 0 errors | 0 errors |
| `dummy_load_cell` | 0 errors | 0 errors |

### 3b. Netgen LVS vs `out/ref_tile_edge_lvs.spice` (sky130A_setup.tcl)

| Check | Result |
|---|---|
| tile, flat (`_lvs`, hier-off) | Circuits match uniquely (17 vs 17 reduced) |
| tile, hierarchical (`_pex`, hier-on) | Circuits match uniquely |
| dummy, flat | Circuits match uniquely |
| dummy, hierarchical | Circuits match uniquely |
| tile, fresh-GDS flat | Circuits match uniquely |
| dummy, fresh-GDS flat | Circuits match uniquely |

### 3c. Geometry-flattened PEX cap audit (1 MHz, 1 mV AC, all ports 0.9 V DC, code=0: en=0)

| Quantity | Tile | Dummy | Match |
|---|---|---|---|
| A-port self `C_ap` / `C_p` | 19.424 fF | 19.762 fF | **+1.74% ✓** (<5%) |
| A-port self `C_an` / `C_n` | 19.057 fF | 19.596 fF | **+2.83% ✓** (<5%) |
| Cross `C_apan` / `C_pn` | −5.341 fF | −5.485 fF | **+2.70% ✓** (<5%) |
| P/N symmetry tile `\|C_ap−C_an\|` | — | — | **1.90% ✓** (<2%) |
| P/N symmetry dummy `\|C_p−C_n\|` | — | — | **0.84% ✓** (<2%) |

B-port spot check (reciprocity): `C_bp`=25.70 fF, `C_bn`=25.63 fF (sym 0.27% ✓).
B-side is heavier (long east routing); the dummy matches the A-port (see §5).

### 3d. SKY130A BSIM4 PEX transient (TT 27 °C, vbias=0.85 V, 1200 ns, score 800–1180 ns)

| Test | Result |
|---|---|
| code=+1 (started anti-phase) corr | **+0.9990 ✓** (>+0.95, in-phase lock) |
| code=−1 (started in-phase) corr | **−0.9988 ✓** (<−0.95, anti-phase lock) |
| code=0 corr (quadrature start) | −0.096 ✓ (\|<0.5\|, uncoupled) |
| code=0 DC tail-channel leakage (quiet CM 0.9 V / differential 1.4/0.4 V) | 304 pA / 156 pA total — **EXCEEDS <1 pA (see §5)** |
| code=0 gate-terminal (en pins, quiet) | 49.6 pA / 49.5 pA (GIDL-dominated) |
| code=0 running en-pin sink (RF gate charge pump, info only) | 0.25 nA / 0.15 nA |

### 3e. Frequency-shift match (free ring + tile(code 0) vs free ring + dummy)

| Ring + load | f0 | Δ |
|---|---|---|
| ring + 1× `tile_edge_cell` (code 0) | 60.213 MHz | — |
| ring + 1× `dummy_load_cell` | 60.057 MHz | **\|Δf\| = 0.26% ✓** (<0.5%) |

## 4. Design bugs found & fixed during signoff (audit trail)

1. `getcell` bbox-origin shift (−0.2 µm): compensated with +0.2 µm placement boxes.
2. Missing via2 at coupler M2 ports (floating spines): added (proven xor-core pattern).
3. En-rail y-typo (wrote oy+0.465 instead of oy+1.625): corrected after LVS showed
   disconnected en nets.
4. Minus-bank double inversion (`XminusBA` swapped gates AND drains = plus): fixed to
   gates-swapped/drains-straight (`bn bp ap an`), matching the XOR-core −1 convention.
   Root-caused by corrM≈0 with correct-looking LVS.
5. Cross-coupled compensation FETs latch the ring (scratch test: f2 halved): abandoned.
6. Forced-tab experiments perturb the operating point: abandoned in favor of R-bleed
   probe (100 MΩ), which showed tab DC is NOT the df lever.
7. Diode-vs-crossed dummy: uniform-diode (gate=drain same rail) required for
   large-signal match (crossed variant: df=66%).

## 5. Honest limits (auditor attention)

1. **code=0 OFF leakage EXCEEDS the <1 pA criterion.** Measured total tail-channel
   subthreshold (Vgs=0, Vds≈0.5–0.8 V, 16× W=2.4/0.8 tails): 304 pA at CM 0.9 V,
   156 pA at differential 1.4/0.4 V; plus ~50 pA/rail gate-terminal GIDL exiting the
   en pins (does not flow ring-to-ring; coupling corr stays ≈0). Root cause: with
   en=0 the floating tabs settle at ~0.5–0.8 V, so tails see finite Vds with Vgs=0.
   No layout/bias change within the fixed v0.2 device sizes can reach 1 pA
   (≈50–300× gap). Recommended v0.3 fix: HVT or L≥2 µm tail FETs, or a stacked
   series switch (would require rebuilding couplers without `getcell`).
2. **Dummy matches the A-port.** B-port loading is ~30% heavier (25.7 fF vs 19.4 fF)
   because bp/bn use long east routing. Reciprocal use should attach dummies to
   A-side-equivalent ports; a B-side variant (east-routing replica) can be generated
   with the same flow if needed.
3. `vk` pin is a reserved NC island (no devices). Tail bias comes from the 1.8 V en
   swing (strong coupling by design; verified no latch-up of swing).
4. Substrate ties exist only on the global VSS rail; virtual-ground switching was
   deliberately NOT used (tap-induced net merging in extraction), hence direct
   digital tail gating.
5. `tb_cap_only.spice` (fast AC-only deck) was used during tuning; final signoff
   numbers above are from `tb_dummy_match.spice` / `tb_edge_func.spice` on final GDS.
