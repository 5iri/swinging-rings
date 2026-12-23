# W3 A1 signoff REPORT — ps_det2f + phase_sense_dff (SKY130A)

Working directory for every command below: `/tmp/swarm_w3/a1`.
GDS + netlists live in `/tmp/swarm_w3/a1/out/`.
Never touched: `/home/lazybanana/github/kuramoto-sky130`.
One ngspice at a time via `/tmp/swarm_w3/bin/ngspice`, runs sequential.

## Deliverables (SHA-256)

| file | sha256 |
|---|---|
| out/ps_det2f.gds | bf6e8b41baa2d6d355cd5b18ce854e1e10b5e732a576284bb6ae87759d746df1 |
| out/phase_sense_dff.gds | 8cbbda3e91269033a5c6ee17111defbbc7012103e33b3fa1db3ff25a57f8ecd5 |

Bounding boxes (top cell, um): `ps_det2f` x=[0.00,50.00] y=[0.20,30.00];
`phase_sense_dff` x=[0.00,30.00] y=[0.20,15.00].

## Reproduction

```sh
cd /tmp/swarm_w3/a1/out
# det2f build + readback
PDK_ROOT=/home/lazybanana/.volare /home/lazybanana/.local/bin/magic -dnull -noconsole -rcfile /home/lazybanana/.volare/sky130A/libs.tech/magic/sky130A.magicrc build_ps_det2f.tcl
PDK_ROOT=/home/lazybanana/.volare /home/lazybanana/.local/bin/magic -dnull -noconsole -rcfile /home/lazybanana/.volare/sky130A/libs.tech/magic/sky130A.magicrc rb_det2f.tcl
# det2f LVS (hier + flat)
/home/lazybanana/.local/bin/netgen -batch lvs "rb_det2f_lvs.spice det2f" "ref_ps_det2f_lvs.spice det2f" /home/lazybanana/.volare/sky130A/libs.tech/netgen/sky130A_setup.tcl lvs_det2f_hier.out
/home/lazybanana/.local/bin/netgen -batch lvs "rb_det2f_flat_lvs.spice det2f_flat" "ref_ps_det2f_lvs.spice det2f" /home/lazybanana/.volare/sky130A/libs.tech/netgen/sky130A_setup.tcl lvs_det2f_flat.out
# det2f corners (sequential, one ngspice at a time)
/tmp/swarm_w3/bin/ngspice -b -o tb_det2f_pex_Tm40.log tb_det2f_pex_Tm40.spice
/tmp/swarm_w3/bin/ngspice -b -o tb_det2f_pex_T27.log tb_det2f_pex_T27.spice
/tmp/swarm_w3/bin/ngspice -b -o tb_det2f_pex_T85.log tb_det2f_pex_T85.spice
# DFF build + readback
PDK_ROOT=/home/lazybanana/.volare /home/lazybanana/.local/bin/magic -dnull -noconsole -rcfile /home/lazybanana/.volare/sky130A/libs.tech/magic/sky130A.magicrc build_phase_sense_dff.tcl
PDK_ROOT=/home/lazybanana/.volare /home/lazybanana/.local/bin/magic -dnull -noconsole -rcfile /home/lazybanana/.volare/sky130A/libs.tech/magic/sky130A.magicrc rb_dff.tcl
# DFF LVS (hier + flat)
/home/lazybanana/.local/bin/netgen -batch lvs "rb_dff_lvs.spice phase_sense_dff" "ref_phase_sense_dff_lvs.spice phase_sense_dff" /home/lazybanana/.volare/sky130A/libs.tech/netgen/sky130A_setup.tcl lvs_dff_rb_hier.out
/home/lazybanana/.local/bin/netgen -batch lvs "rb_dff_flat_lvs.spice dff_flat" "ref_phase_sense_dff_lvs.spice phase_sense_dff" /home/lazybanana/.volare/sky130A/libs.tech/netgen/sky130A_setup.tcl lvs_dff_flat.out
# DFF corners (sequential)
/tmp/swarm_w3/bin/ngspice -b -o tb_dff_pex_Tm40.log tb_dff_pex_Tm40.spice
/tmp/swarm_w3/bin/ngspice -b -o tb_dff_pex_T27.log tb_dff_pex_T27.spice
/tmp/swarm_w3/bin/ngspice -b -o tb_dff_pex_T85.log tb_dff_pex_T85.spice
```

Reference netlists: `out/ref_ps_det2f_lvs.spice`, `out/ref_phase_sense_dff_lvs.spice`
(exact copies of the golden `phase_sense_dff` / det2f subckts).
Testbenches: `out/tb_det2f_pex.spice` (+ `tb_det2f_pex_T{m40,27,85}.spice`),
`out/tb_dff_pex.spice` (+ `tb_dff_pex_T{m40,27,85}.spice`).

## DRC (Magic drc(full), build + fresh GDS readback)

| macro | build DRC | readback DRC |
|---|---|---|
| ps_det2f | 0 errors (`build_det2f.log`) | 0 errors (`rb_det2f.log`) |
| phase_sense_dff | 0 errors (`build_dff.log`) | 0 errors (`rb_dff.log`) |

## LVS (Netgen, sky130A_setup.tcl)

| check | devices | nets | result |
|---|---|---|---|
| det2f hier (`lvs_det2f_hier.out`) | 21 vs 21 | 17 vs 17 | Circuits match uniquely |
| det2f flat (`lvs_det2f_flat.log`) | — | — | Circuits match uniquely |
| DFF hier (`lvs_dff_hier.out`, `lvs_dff_rb_hier.out`) | 21 vs 21 | 17 vs 17 | Circuits match uniquely |
| DFF flat (`lvs_dff_flat.out`) | 21 vs 21 | 17 vs 17 | Circuits match uniquely |

DFF reference is the 21-FET `phase_sense_dff`
(7-FET sense + 4-FET clocked inverter + 2-FET clk inverter
+ 4-FET static latch + 4-FET q/qn buffer).
Notable fix vs earlier iterations: the VDD-drop loop wrongly shorted
`Xci_pmid`'s `mid_a` (a signal diffusion, not VDD) to the rail;
`m_pm` was removed from the VDD-drop list. Di vertical was extended to
`$p_cy` (it previously stopped at 10.5, splitting di). dq N↔P was stitched
with an M2 jog at (5.80–6.12, 7.20–8.20). The q/latch/mid/clk collisions
from 0.30-spaced M2 tracks and M1 overlaps were resolved by moving
`clkn_T` to y=8.40, deleting the dead clk M2 island, shortening `clkn_B`
to x=17.20, moving mid-V to x=24.00–24.32, joining latch halves with an
M1 vertical (22.85–23.05) + vias, and routing q over the mid vertical at
M2 y=12.5.

## PEX transient, 3 corners (tt models + `.temp` sweep)

### det2f — differential 33 MHz in, 384 fF quadrant load, f ratio vs 2.000x

| corner | quad swing (Vpp) | f ratio (fout/33 MHz) | power (uW) |
|---|---|---|---|
| -40 °C (`tb_det2f_pex_Tm40.log`) | 2.049 | 1.99967 | 188.8 |
| 27 °C (`tb_det2f_pex_T27.log`) | 2.032 | 1.99967 | 199.5 |
| 85 °C (`tb_det2f_pex_T85.log`) | 2.083 | 1.99928 | 219.0 |

Requirement: ≥1.75 Vpp at 2.000× f_REF into 384 fF — **pass** all corners
(swing 2.03–2.08 Vpp, ratio 1.9993–1.9997).

### phase_sense_dff — 30 MHz differential sine in, 20 MHz clk, 10 fF loads

The extracted cell is a **transparent-high latch with non-inverting capture**
(`q` = `ip>in` at the rising edge, `q` follows data while `clk=1`, holds on
the falling edge; `qn` complementary). Verified by time-point probes, not
window averages: `q112` (+3.7 ns after a diff>0 rise) = 1.8,
`q130` (after data crosses low during the same high phase) = 0,
`q162` (+3.7 ns after a diff<0 rise) = 0, `qn` complementary each time.

| corner | q112 (cap 1) | qn112 | q162 (cap 0) | qn162 | q130 (follow) | su01 (setup 0→1) | su10 (setup 1→0) | ho (hold) | cap (fF) | pwr (uW) |
|---|---|---|---|---|---|---|---|---|---|---|
| -40 °C | 1.800 | ~0 | ~0 | 1.800 | ~0 | 1.800 | ~0 | 1.800 | 11.33 | 35.53 |
| 27 °C | 1.800 | ~0 | ~0 | 1.800 | ~0 | 1.800 | ~0 | 1.800 | 9.64 | 36.73 |
| 85 °C | 1.800 | ~0 | ~0 | 1.800 | ~0 | 1.800 | ~0 | 1.800 | 9.03 | 37.90 |

Pass criteria used: high levels >1.6 V, low levels <0.2 V.
- `q112/qn112`, `q162/qn162`: clean complementary full-swing capture of
  both polarities at every corner.
- `q130≈0`: transparency documented (data crossed low mid-high-phase,
  `q` followed) — expected latch behavior, not a failure.
- `su01>1.6` with data transition ending 1.0 ns before the rise, and
  `su10<0.2` likewise: **setup ≤1 ns demonstrated both directions**.
- `ho>1.6` with data changing 0.5 ns after the *falling* (closing) edge:
  **hold ≤0.5 ns after close demonstrated**.
- Input cap: effective large-signal value from `i(Vip)` amplitude at
  30 MHz, `C=I/(2πf·0.5 V)`; ~9–11 fF across corners.
- Power: functional-DUT `avg(i(Vdd))·1.8 V` over 100–350 ns; 35.5–37.9 uW.

## Honest limits

- PEX corners are **tt models + temperature only** (`sky130.lib.spice tt`
  with `.temp -40/27/85`); no ss/ff skews, no Monte Carlo, no EM/IR analysis.
- Setup (≤1 ns) / hold (≤0.5 ns after close) are **single-point bounds**,
  not binary-searched values and not silicon data. An earlier 0.8 ns-setup
  probe passed; the reported 1.0 ns bound is the TB's operating point.
- The DFF is a **transparent-high latch**, not a master-slave flop: `q`
  follows data while `clk=1`. A "hold vs rising edge" test is meaningless
  here (a post-rise data change propagates by design); hold is therefore
  specified vs the falling (closing) edge. System use must keep data stable
  through the high phase or treat the part as a latch.
- Input cap is a large-signal effective value from transient gate current
  (includes Miller), not a small-signal `.ac` extraction.
- Det2f numbers are carried from the completed W5-baseline signoff
  (build/readback logs and TB logs listed above); det2f layout was frozen
  and not re-touched during the DFF debug.
