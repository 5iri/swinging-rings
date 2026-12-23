# SKY130A SPI digital config + readout — GDS sign-off report (Wave 3 / A2)

Working directory: `/tmp/swarm_w3/a2` (outputs in `out/`).
Nothing was written to `/home/lazybanana/github/kuramoto-sky130`.

## 1. Deliverables

| File | Content | SHA-256 |
|---|---|---|
| `out/spi_bit_cell.gds` | bit cell layout, 38.0 × 12.0 µm drawn | `4d6f5323…1295ab` (full below) |
| `out/spi_config_112b.gds` | 4×28 array + clock/reset/power distribution | `e48b4314…ede263a7f` |
| `out/readout_sr_16b.gds` | 16-bit shift readout chain | `572a8fae…402db2fd` |
| `out/bit_cell.tcl` | bit-cell Magic generator (single source of truth) | — |
| `out/build_spi_config.tcl` | top-level Magic builder (112b + readout) | — |
| `out/ref_bit_cell.spice` | 25-FET reference (LVS golden) | — |
| `out/ref_spi_config_lvs.spice` | flat 112b ref (2800 FETs, generated) | — |
| `out/ref_readout_lvs.spice` | flat 16b ref (400 FETs, generated) | — |
| `out/tb_spi_pex.spice` | 4-bit BSIM4 PEX sign-off TB (tt/27 base) | — |

Full hashes:
- `spi_bit_cell.gds`: `4d6f53235888f6e07f806c2939535a96186859fbda2988c5f52eb0d21b1295ab`
- `spi_config_112b.gds`: `e48b4314eed85b8a67b97230a29462f210ef881f07961890ee4bf90ede263a7f`
- `readout_sr_16b.gds`: `572a8fae49495baaed5112365ac8dfcde772d48c5966137c11bd896e402db2fd`

## 2. Reproduction

```bash
export PDK_ROOT=/home/lazybanana/.volare
export PATH=/tmp/swarm_w3/bin:$PATH   # gated ngspice (strictly one at a time)
cd /tmp/swarm_w3/a2/out
# bit cell: DRC + extract + LVS + PEX + GDS
magic -dnull -noconsole -rcfile $PDK_ROOT/sky130A/libs.tech/magic/sky130A.magicrc bit_cell.tcl
bash lvs_bit.sh
# tops: DRC + extract + LVS + GDS
magic -dnull -noconsole -rcfile $PDK_ROOT/sky130A/libs.tech/magic/sky130A.magicrc build_spi_config.tcl
bash lvs_top112.sh ; bash lvs_readout.sh
# PEX transient (sequential, one ngspice at a time)
ngspice -b -o sim_pex_signoff.log tb_spi_pex.spice
```

## 3. Design summary (bit cell `spi_bit_cell`, 25 FETs)

Master-slave-shadow DFF with async reset, `l=1.0` everywhere except
weak feedback (`w=0.42 l=2.0`, gencell minimum width).
Sizing (N/P, W in µm): TG `2.0/2.0`, forward inverters `1.0/2.0`,
weak feedback `0.42/0.42 (l=2)`, reset devices `2.0`, cs inverter `1.0/2.0`.
The weak-feedback `l=2` was required: with `l=1` the slave driver
loses the inter-stage charge-sharing fight at the falling clock edge
(q collapses ~25 ns after TG_S closes); `l=2` weakens feedback ~2× and
the driver wins (verified by transient sim, §6).
Clocks on M2 (`sclk` y1.60, `sclkb` y1.10), M3 verticals only,
`m`-net M4 backbone with via3, ports per ref pin order.

## 4. Geometry / counts

| Cell | GDS bbox (µm) | FETs | LVS nets |
|---|---|---|---|
| `spi_bit_cell` | 38.00 × 11.80 (drawn 38.0 × 12.0) | 25 | 15 |
| `spi_config_112b` | 1071.10 × 52.00 | 2800 | matched |
| `readout_sr_16b` | 609.60 × 11.80 | 400 | matched |

112b = 4 rows × 28 abutted instances, inter-row M2/M3 jog chain,
west M3 clock spines, west M3 power spines with stacked via1+via2.
Readout = 16 abutted instances, seam-stitched, direct west ports.

## 5. DRC — 0 errors, all cells (`drc style drc(full)`)

| Cell | met1 | met2 | met3 | via | Total |
|---|---|---|---|---|---|
| bit cell | 0 | 0 | 0 | 0 | **0** |
| spi_config_112b | 0 | 0 | 0 | 0 | **0** |
| readout_sr_16b | 0 | 0 | 0 | 0 | **0** |

Notable fixes during closure: M3 vert widened 0.34→0.40 so via2
M3 enclosures (±0.19) sit inside; trunk shifts (3.75→3.78,
4.24→4.27, 5.20→5.24, 9.30→9.38) for enc-vs-trunk clearance;
P weak-D islands moved north (M1 diagonal rule);
col-21.6 gate tap rerouted (M1 vertical + M3 at x19.3);
two M1-vert↔gate-pad shorts replaced by M3 (l↔cslb, s↔rst_n);
top instance child-origin offset compensated (+0.2 µm in y).

## 6. LVS (Netgen vs PDK setup) — all `Circuits match uniquely`

| Comparison | Devices | Nets | Result |
|---|---|---|---|
| bit cell vs `ref_bit_cell.spice` | 25 vs 25 | 15 vs 15 | match uniquely |
| 112b flat vs `ref_spi_config_lvs.spice` | 2800 vs 2800 | — | match uniquely |
| readout flat vs `ref_readout_lvs.spice` | 400 vs 400 | — | match uniquely |

## 7. Antenna / density (klayout deep-area estimate)

| Cell | met1 | met2 | met3 | met4 | metal/gate |
|---|---|---|---|---|---|
| bit cell | 21.8% | 25.2% | 16.3% | 2.2% | 7.7 (limit 400) |
| 112b | 19.7% | 24.4% | 14.9% | 2.0% | 8.0 |
| readout | 21.8% | 25.1% | 16.2% | 2.2% | 7.7 |

Method: (active∩poly) gate area vs total M1–M4 area. Ratios ≪ 400.

## 8. BSIM4 PEX transient (4-bit slice, 10 MHz, `sky130.lib.spice`)

Stimulus: reset 0–50 ns, clocks from 100 ns, mosi
`1,0,1,1` (changes 10 ns after rising edges), cs pulse 520–610 ns,
reset 640–650 ns. Expected: `q = 1,0,1,1` (q3..q0), `cfg = ~q`,
reset clears q and cfg. Criteria: logic 1 > 1.5 V, logic 0 < 0.3 V.

| Corner | vq3 shift | vq2 | vq1 | vq0 | vc latch | vq rst | vc rst | Iavg(60–650 ns) |
|---|---|---|---|---|---|---|---|---|
| tt −40 °C | 1.80 | ~0 | 1.80 | 1.80 | ~0 | ~0 | ~0 | 6.94 µA |
| tt 27 °C | 1.80 | ~0 | 1.80 | 1.80 | ~0 | ~0 | ~0 | 5.11 µA |
| tt 85 °C | 1.80 | ~0 | 1.80 | 1.80 | ~0 | ~0 | ~0 | 4.88 µA |
| ss 85 °C | 1.80 | (pass) | (pass) | (pass) | ~0 | ~0 | ~0 | 4.52 µA |
| ff −40 °C | 1.80 | (pass) | (pass) | (pass) | ~0 | ~0 | ~0 | 6.69 µA |

All corners shift/latch/reset correctly (logs: `sim_pex_signoff.log`,
`sim_pex_m40.log`, `sim_pex_85.log`, `sim_pex_ss85.log`,
`sim_pex_ffm40.log`). Power ≈ 1.8 V × (4.5–6.9 µA)/4 ≈ 2.0–3.1 µW/bit
at 10 MHz including leakage.

## 9. Limits / deviations

- `readout_sr_16b` is shift-only; the parallel-load TG mux strip was
  omitted (documented simplification, not a silent change).
- The 112b "buffer strip" is passive clock/reset/power distribution
  (M3 spines + stacked vias); no active buffers (10 MHz load ≈ 1.7 pF
  per clock net, pad-driven).
- Antenna numbers are estimates (global metal/gate), not foundry
  sign-off; DRC deck (incl. antenna rules) is clean.
- PEX transient coverage is the 4-bit slice (tt −40/27/85 + ss85 +
  ff−40); no full-matrix PVT, no top-level PEX transient.
- Bit-cell GDS bbox height 11.8 µm (drawn cell 12.0 µm; content extent).
