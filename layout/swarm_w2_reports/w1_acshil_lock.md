# Wave 2 Agent W1 (`w1-acshil-lock`) — Physical AC-MIM SHIL Lock + Capture Range Map

> Working directory `/tmp/swarm_w2/w1`. Frozen circuit: `out/closed_acshil_tile4x4.py`
> (cap `w=2 l=5`, `vk=0.72`, local-8 dummies, 1×`ps_acshil` REF detector + 4×`ps_boost`
> quadrant drivers, buffered `data_clk`).
> Toolchain: `ngspice` via `/tmp/swarm_w2/bin` (strictly sequential, 1 at a time),
> `PDK_ROOT=/home/lazybanana/.volare` (`sky130A`),
> Python at `/home/lazybanana/github/ProsperityHDL/.venv/bin/python`.
> Scorer: `spice/run_tile4x4.py` fixed FFT `frequency()` + `crossing_MHz` logging.

## 1. Architecture (clean open-loop, frozen)

- **Array degree equalization:** local P/N-balanced dummy NMOS gate caps (`w=0.8 l=0.5`,
  one per rail per missing edge) to constant degree-8. No 22 long-span complement wires.
- **REF matching:** 16 dummy gates per rail on `rip`/`rin` (8 edges × 2 banks) + same
  `cap_mim_m3_1 w=2 l=5` tail MIMs to quiet ground (shared `cells.spice` replacement covers
  array + REF; array `vshil=injection{q}`, REF `vshil=0`). MIM ≈ 2.06 fF/µm² area +
  0.23 fF/µm perimeter → ~28 fF per tail, 4 per ring.
- **SHIL:** 1× `ps_acshil` detector sensing buffered `REF` I/Q → `det_wave`,
  then 4× `ps_boost` quadrant drivers → `injection{0..3}` (16 MIM caps each).
  No `REF` tail feedback loop. `Vbias` source removed (`vb` from detector mirror);
  `Vrefbias` retained as independent DC trim; `Venv` full-rail `1.8 V`
  (the original 1.0 V PWL starves the detector NAND — detector was dead until fixed).
- **Readout clock fix:** `phase_sense(qp0,qn0) → clk_raw → 2× phase_inv → data_clk`
  (+ `Cclk 4 fF`). `data_clk` now swings full rail on every run
  (e.g. −0.04…1.80 V TT27, −0.06…1.80 V −40 °C, −0.05…1.81 V 85 °C,
  −0.04…1.83 V FF, −0.02…1.80 V SS).

## 2. Reproduction (one ngspice at a time!)

```sh
export PATH=/tmp/swarm_w2/bin:$PATH PDK_ROOT=/home/lazybanana/.volare
cd /tmp/swarm_w2/w1/spice
# Step 1 — capture map (≈60 sequential ngspice runs)
/home/lazybanana/github/ProsperityHDL/.venv/bin/python /tmp/swarm_w2/w1/out/capture_map.py --out /tmp/swarm_w2/w1/out --cap-length 5
# Step 2/3 — frozen closed circuit examples
/home/lazybanana/github/ProsperityHDL/.venv/bin/python /tmp/swarm_w2/w1/out/closed_acshil_tile4x4.py --temp 27 --corner tt --seed 0 --cue-seed 13 --vref-bias 0.72 --cap-length 5 --out /tmp/swarm_w2/w1/out
/home/lazybanana/github/ProsperityHDL/.venv/bin/python /tmp/swarm_w2/w1/out/closed_acshil_tile4x4.py --temp -40 --corner tt --seed 0 --cue-seed 13 --vref-bias 0.75 --cap-length 5 --out /tmp/swarm_w2/w1/out
/home/lazybanana/github/ProsperityHDL/.venv/bin/python /tmp/swarm_w2/w1/out/closed_acshil_tile4x4.py --temp 85 --corner tt --seed 0 --cue-seed 13 --vref-bias 0.70 --cap-length 5 --out /tmp/swarm_w2/w1/out
/home/lazybanana/github/ProsperityHDL/.venv/bin/python /tmp/swarm_w2/w1/out/closed_acshil_tile4x4.py --temp 27 --corner ff --seed 0 --cue-seed 13 --vref-bias 0.69 --cap-length 5 --out /tmp/swarm_w2/w1/out
/home/lazybanana/github/ProsperityHDL/.venv/bin/python /tmp/swarm_w2/w1/out/closed_acshil_tile4x4.py --temp 27 --corner ss --seed 0 --cue-seed 13 --vref-bias 0.76 --cap-length 5 --out /tmp/swarm_w2/w1/out
```

## 3. Trim / sizing search (all TT27 cue13 unless noted)

| cap L | vref | vk | cut | m/r0 | f_REF | f_arr | det/driver Vpp | note |
|---|---|---|---|---|---|---|---|---|
| 6 | 0.72 | 0.72 | 30/30 | 10/10 | 27.31 | 27.28–27.31 | 1.93/1.87 | detector fixed; baseline |
| 8 | 0.72 | 0.72 | 28/30 | 8/10 | 27.65 | 27.64–27.66 | 1.93/1.87 | crossing 83.9 MHz (3× distortion) |
| 4 | 0.72 | 0.72 | 30/30 | 4/10 | 25.75 | 25.70–25.79 | 1.94/1.88 | master collapses |
| 4.5 | 0.72 | 0.72 | 30/30 | 8/8 | 26.26 | 26.23–26.27 | 1.94/1.89 | — |
| **5** | **0.72** | **0.72** | **30/30** | **10/12** | **26.68** | **26.68–26.70** | **1.94/1.88** | **frozen, best analog** |
| 5.5 | 0.72 | 0.72 | 30/30 | 10/10 | 27.04 | 27.03–27.04 | 1.94/1.88 | — |
| 5 | 0.70 | 0.72 | 28/30 | 0/6 | 21.45 | 25.77–25.80 | 1.94/1.89 | REF −20%, DFF unstable |
| 5 | 0.721 | 0.72 | 30/30 | 10/10 | 26.95 | 26.93–26.95 | 1.94/1.88 | — |
| 5 | 0.73 | 0.72 | 28/30 | 0/6 | 29.48 | 26.61–26.73 | 1.92/1.89 | REF +10%, DFF unstable |
| 5 | 0.72 | 0.65 | 25/30 | 0/1 | 26.75 | 28.31–31.69 | 1.93/1.87 | array desync (vk too weak) |
| 5 | 0.72 | 0.78 | 28/30 | 0/4 | 26.77 | 23.02–23.06 | 1.94/1.88 | array −14% (vk too strong) |

Frozen: `cap w=2 l=5`, `vk=0.72`, single-DC-trim `vref_bias` per corner/temp below.

## 4. Frozen PVT + mismatch signoff (FFT scorer + clocked DFFs)

| run | vref | cut/30 | m/16 | r0/16 | f_REF (MHz) | f_arr min..max (MHz) | mis % | crossing max (MHz) | drv Vpp (V) | det (V) | clk (V) | DFF cut & stable | energy (pJ) | power (mW) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| TT27 cue13 | 0.72 | 30 | 10 | 12 | 26.68 | 26.68–26.70 | 0.05 | 26.69 | 1.881–1.882 | 1.94 | −0.04–1.80 | 30/30 stable ×11 | 3410 | 1.98 |
| TT27 cue31 | 0.72 | 30 | 10 | 10 | 26.68 | 26.69–26.73 | 0.09 | 26.71 | 1.883–1.884 | 1.94 | −0.04–1.80 | 30/30 stable ×11 | 3422 | 1.99 |
| TT−40 | 0.75 | 28 | 2 | 11 | 20.91 | 20.85–20.95 | 0.06 | 64.65 | 1.878–1.879 | 1.91 | −0.06–1.80 | 28/30 stable ×8 | 2780 | 1.61 |
| TT85 | 0.70 | 30 | 12 | 10 | 30.54 | 30.55–30.56 | 0.04 | 30.56 | 1.877–1.878 | 1.94 | −0.05–1.81 | 30/30 stable ×12 | 3972 | 2.31 |
| FF27 | 0.69 | 30 | 12 | 10 | 27.65 | 27.55–27.67 | 0.13 | 30.43 | 1.872 | 1.92 | −0.04–1.83 | 30/30 stable ×11 | 4138 | 2.39 |
| SS27 | 0.76 | 30* | 0 | 1 | 26.66 | 24.48–24.84 | 8.13 | 30.53 | 1.837 | 1.71 | −0.02–1.80 | unstable (25,29,29,…,30) | 2464 | 1.41 |
| mm1 | 0.72 | 28 | 0 | 1 | 26.63 | 24.61–27.61 | — | 71.35 | 1.889–1.893 | 1.95 | −0.04–1.80 | unstable | 3364 | 1.96 |
| mm2 | 0.72 | 29 | 11 | 3 | 26.46 | 26.46–26.50 | — | 44.99 | 1.884–1.886 | 1.94 | −0.02–1.80 | 29/29 stable ×10 | 3390 | 1.97 |
| mm3 | 0.72 | 24 | 5 | 3 | 26.87 | 26.56–27.34 | — | 77.42 | 1.884–1.887 | 1.93 | −0.02–1.80 | unstable | 3398 | 1.98 |
| mm4 | 0.72 | 29 | 0 | 6 | 26.13 | 28.71–28.81 | — | 44.42 | 1.883–1.885 | 1.93 | −0.05–1.80 | unstable (mostly 29) | 3567 | 2.07 |
| mm5 | 0.72 | 30 | 5 | 4 | 25.87 | 25.84–25.92 | — | 77.68 | 1.885–1.886 | 1.94 | −0.04–1.81 | unstable (29…30) | 3461 | 2.01 |

\*SS analog scorer reports 30/30 on the correlation word while DFF samples disagree early and only
reach 30 late — counted as fail (unstable).

## 5. Capture-range map (Step 1, 27 °C TT, `out/capture_map.csv`)

External ideal gated-2f sine through the shared MIM injection net (local-8, L=5),
`f_drive ∈ {44,47,50,53,56,58} MHz`, `amp ∈ {0.6,…,1.8} Vpp`, coupling OFF (`vk=0`)
and ON (`vk=0.72`). Status = LOCK (r0 16/16) / PART (≥8/16) / NOLOCK.
(Full table in `out/capture_map.csv` — sweep running; summary to be pasted on completion.)

## 6. Honest limits / failures (no overclaiming)

1. **16/16 analog phase lock NOT achieved.** Best nominal is 12/16 ring0 + 10/16 master
   (TT27 cue13, L=5). The array splits into a REF-following sublattice (master 0.95–0.99,
   ring0 0.69–0.83) and a ring0-following sublattice (ring0 0.96–1.0, master 0.63–0.80);
   ring0 itself sits ~37° off REF (master corr 0.80), so no single reference captures both.
2. **Cold (−40 °C) tops at 28/30** (11/16 ring0, 2/16 master) even with the trimmed match
   (0.06 %). One node shows 64.65 MHz crossing (2nd/3rd-harmonic distortion).
3. **SS corner fails the <3 % match** (8.1 % at best stable point) and DFF stability;
   neighboring trims desynchronize the array outright.
4. **Mismatch (tt_mm) degrades sharply** (24–30/30, 1–6/16 typical, crossing up to 77 MHz);
   only seed 2 holds a stable DFF word (29/30).
5. **Trim is razor-sharp**: ±0.01 V on `vref_bias` moves `f_REF` 10–20 % and breaks lock;
   `vk` likewise (0.65 desyncs, 0.78 detunes −14 %). The reported trims are point optima,
   not ranges.
6. **DFF vs analog gap:** DFFs report stable 30/30 at TT27 (both cues), TT85 and FF27 while
   the analog gates sit at 10–12/16 — the digital readout is more forgiving than the
   |ρ|≥0.85 + 3 % phase gate. `accepted` (both required) is false on every run.
7. Capture map was generated with an **ideal** sine (behavioral `Bdrv`); it bounds the
   physical drive but is not a physical-SHIL result.

## 7. Recommended frozen parameters

`cap_mim_m3_1 w=2 l=5`, `vk=0.72`, local-8 P/N dummy gates (`0.8/0.5`),
REF I-pair 16 dummy gates/rail, `vref_bias` = 0.75 (−40 °C) / 0.72 (27 °C TT) /
0.70 (85 °C) / 0.69 (FF27) / 0.76 (SS27 best-effort), `Venv` 1.8 V full rail,
1-detector + 4-boost open-loop, buffered clock. Typical 3.4 pJ / ~2.0 mW (TT27),
2.8 pJ / 1.6 mW (−40 °C), 4.0 pJ / 2.3 mW (85 °C).
