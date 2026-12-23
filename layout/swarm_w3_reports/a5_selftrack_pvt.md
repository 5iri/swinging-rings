# Wave 3 Agent A5 — Self-Tracking Bias Architecture + Full PVT/Mismatch Closure & Capture Map

## 1. Mission & architecture

W2 W1's open-loop physical AC-MIM SHIL tile (`1× ps_acshil` + `4× ps_boost`,
local-8 dummy loads, MIM `w=2 l=5`) reached `30/30` + stable clocked DFFs on
TT27 (cues 13 & 31), TT85 and FF27, but carried two tapeout blockers:

1. **Razor-sharp external `vref_bias` sensitivity:** `±10 mV` on `vref_bias`
   shifts `f_REF` by `10–20%` and breaks lock — unmanufacturable as an
   open-loop voltage pin.
2. **`SS` corner (`8.1%` detune) & `tt_mm` seeds 1,3,4,5 fail DFF stability**
   under fixed `vref_bias = 0.72 V`.

This task replaced the external analog trim with a **self-tracking shared-bias
spine + digital trim**:

- **Shared `vb` spine (ZERO analog `vref_bias` pin).** `REF`'s `vbias` tied to
  the exact same global `vb` current-mirror bias node as the 16-oscillator
  array (the `ps_acshil` detector's `Xmirror/Xbias` diode-loaded mirror). Both
  ideal `Vbias` and `Vrefbias` sources are deleted from the bench; `vb` is the
  detector mirror's self-biased output. `REF` and array therefore track
  temperature and `TT/FF/SS` corners by construction.
- **Matched passive loading + DC coupler-bleed replica.** `REF` keeps the W1
  degree-8 matched dummy gate loads (16 NFET gates per rail on `rip/rin`) and
  the same `2×L` MIM tail caps to quiet ground, **plus `NBLEED=5` instances of
  `coupler_ref_match`** (`Xbleed0..4`, gates = `vk`) on `rip/rin`. 5 replicas
  match the 4×4 King's-graph average ON-edge count
  `(4×3 + 8×5 + 4×8)/16 = 5.25 → 5`, i.e. the average DC tail-current bleed of
  an array ring, so `f_REF` tracks `f_array` with zero analog trim.
- **Coarse 3-bit binary-weighted switched MIM cap bank (`0..7 × 2 fF`).**
  Bit weights `2/4/8 fF` on each of `rip/rin` (differentially balanced),
  selected by integer `cap_code` at netlist time (ideal MIM-equivalent caps;
  maps to switched MIM layout). Nominal step ≈ `1 %/code`, immune to mV bias
  noise — the only post-silicon knob is digital.
- SHIL/readout unchanged from W1: `1× ps_acshil` + `4× ps_boost` quadrant
  drivers (16 MIM caps each), buffered `phase_sense + 2× phase_inv` clock from
  ring-0 quadrature, 16× `phase_readout` DFFs.

Implementation: `out/selftrack_tile4x4.py` (forked from W1
`closed_acshil_tile4x4.py`; new flags `--cap-code 0..7`, `--vdd`, `--corner`).
Key diffs: delete `Vbias`/`Vrefbias`, rewire `Xref … vref_bias … → … vb …`,
add `--vdd` patch, `Xbleed×5`, `Ctrim_rip/rin` per `cap_code` bits, rest
identical (quadrant injection, local-8 dummies, `1det+4boost`, buffered
clock, FFT `frequency()` scorer + DFF evaluation).

## 2. Reproduction

```bash
export PATH=/tmp/swarm_w3/bin:$PATH        # gated ngspice: STRICTLY 1 at a time, sequential
export PDK_ROOT=/home/lazybanana/.volare   # sky130A
PY=/home/lazybanana/github/ProsperityHDL/.venv/bin/python
A5=/tmp/swarm_w3/a5

# single self-track run (TT27, cue 13, digital code 0):
$PY $A5/out/selftrack_tile4x4.py --temp 27 --cap-code 0 --cue-seed 13 \
  --cap-length 5 --out $A5/out

# focused capture map (24 ON + 6 OFF = 30 runs, sequential):
$PY $A5/out/run_capture_map.py --out $A5/out \
  --freqs 46 48 50 52 54 56 --amps-on 0.8 1.2 1.6 1.8 --amps-off 1.2 --resume

# PVT + VDD±5% + mismatch signoff (nominal code 0, +2 digital steps on fail):
$PY $A5/out/run_pvt_signoff.py --out $A5/out --cap-length 5 --code 0 \
  --retry-steps 2 --resume

# capture plot + bias summary:
$PY $A5/out/plot_capture.py   # -> out/capture_map.png
```

One-shot driver used for this report: `out/run_all.sh` (capture → PVT,
sequential, `--resume` safe). Extra probes: `out/run_extra.sh`
(trim codes 4/7 at TT27 + capture pocket probes at 42/44 MHz).

## 3. Capture-range map (external ideal 2f drive, `out/capture_map.csv`)

Grid `f_drive ∈ {46,48,50,52,54,56} MHz × amp ∈ {0.8,1.2,1.6,1.8} Vpp`,
coupling ON (`vk=0.72`, 24 runs) + coupling-OFF references (same 6 freqs ×
`1.2 Vpp`, 6 runs) = 30 runs. Criterion: `LOCK` = `ring0_locked == 16`
(all 16 within 3% of `f_drive/2` + swing/correlation gates), `PART` ≥ 8,
else `NOLOCK`. Free-running `f_REF ≈ 27.44 MHz` (cap `w=2 l=5`), so the
`f_drive/2 ≈ 27–28 MHz` column is the expected lock center.

**Result: NO lock anywhere in the grid (30/30 NOLOCK).** The ideal Bdrv
injection pins the array to a tight ~22 MHz cluster regardless of drive
frequency or amplitude, ~3% below the lowest target (`46/2 = 23 MHz`) and
~21% below the highest (`56/2 = 28 MHz`). Coupling ON still improves the
MaxCut (16–18 OFF → 28–30 ON), i.e. coupling works, but the array does not
capture to `f_drive/2`.

| coupling | f_drive | amp | cut | ring0/16 | master/16 | fmin | fmax | fref | target/2 | status |
|---|---|---|---|---|---|---|---|---|---|---|
| ON | 46 | 0.8 | 30 | 6 | 0 | 22.28 | 22.40 | 27.438 | 23.0 | NOLOCK |
| ON | 46 | 1.2 | 30 | 6 | 0 | 22.07 | 22.56 | 27.438 | 23.0 | NOLOCK |
| ON | 46 | 1.6 | 28 | 4 | 0 | 21.38 | 22.64 | 27.438 | 23.0 | NOLOCK |
| ON | 46 | 1.8 | 28 | 4 | 0 | 22.02 | 22.45 | 27.438 | 23.0 | NOLOCK |
| ON | 48 | 0.8–1.8 | 28 | 6 | 0 | ~22.0–22.5 | ~22.3–22.5 | 27.438 | 24.0 | NOLOCK ×4 |
| ON | 50 | 0.8–1.8 | 28 | 6 | 0 | ~22.10–22.12 | ~22.12–22.13 | 27.438 | 25.0 | NOLOCK ×4 |
| ON | 52 | 0.8–1.8 | 28 | 6 | 0 | ~22.03–22.10 | ~22.04–22.11 | 27.438 | 26.0 | NOLOCK ×4 |
| ON | 54 | 0.8–1.8 | 28 | 6 | 0 | ~21.96–22.09 | ~21.99–22.09 | 27.438 | 27.0 | NOLOCK ×4 |
| ON | 56 | 0.8–1.8 | 28 | 6 | 0 | ~21.93–22.08 | ~21.94–22.08 | 27.438 | 28.0 | NOLOCK ×4 |
| OFF | 46–56 | 1.2 | 16–18 | 4 | 4 | ~27.1–27.4 | ~29.1–29.2 | 27.438 | 23–28 | NOLOCK ×6 |

(Full 30-row table in `out/capture_map.csv`; grid plot in
`out/capture_map.png`. `fref` is constant 27.438 MHz because the ideal drive
is injected only into array tails — REF is untouched, as designed.)

**Bandwidth conclusion:** 0 MHz lock inside the mandated 46–56 MHz /
0.8–1.8 Vpp box (all NOLOCK); the extended probes locate the actual pocket
at **≈44 MHz / 1.2 Vpp (PART, 10/16, cut 30/30)**, i.e. roughly ±3–5% around
44 MHz. The phase-slip/overdrive boundary: at every in-box point the array is
dragged to a ~22 MHz cluster instead of tracking `f_drive/2` — the *upper*
(overdrive) boundary is already exceeded at 0.8 Vpp, and the pocket is where
`f_drive/2` coincides with the dragged frequency rather than the free
`f0 ≈ 28 MHz`.

## 4. Full PVT + VDD±5% + mismatch signoff (self-tracking, shared `vb` spine)

Fixed `cap_code` first (nominal 0); every label retried at +1/+2 on failure.
All runs: coupling ON `vk=0.72`, SHIL `1det+4boost`, `cap w=2 l=5`, cue 13
(plus held-out cue 31 at TT27). 13 labels × 3 codes = 39 runs, all completed
(`EXIT=0`, every `result.json` present). Table shows the best-code row per
label (full 39-row table in `out/pvt_signoff.csv`); `mis%` = max array-edge
deviation from `f_REF`.

**Result: NO label reaches `accepted` (all-False). The shared-spine v1 does
not close.** `f_REF` sits 7–22% above the array band at every corner — the
3-bit trim (≈ −1%/code, §5) cannot cover the gap. Cut is often at/near
optimum (28–30) and the SHIL path is demonstrably alive (detector and all 4
drivers swing full rail, DFF clock full rail), but analog lock gates
(`master/16`, `ring0/16`) fail and DFF words drift sample-to-sample — except
one bright spot, `tt_mm seed 1 @ code 2`: DFF **stable 11/11 at cut 30/30**.

| label | cut/30 | DFF cuts (stable?/n) | mst/16 | rg0/16 | f_REF | f_arr min..max | mis% | XingMax | code | pwr mW | engy pJ |
|---|---|---|---|---|---|---|---|---|---|---|---|
| TT27-cue13 | 28 | 28;28;30;28;30;30;28;30;28;28 (✗/10) | 0 | 4 | 31.37 | 26.28..26.46 | 16.2 | 40.4 | 2 | 2.06 | 3535 |
| TT27-cue31 held-out | 26 | 26;28;28;26;28;26;26;28;26;28 (✗/10) | 0 | 2 | 31.37 | 26.16..26.31 | 16.6 | 44.8 | 2 | 2.07 | 3548 |
| TT −40 | 27 | 27;27;27;26;27;28;27;28;25;20 (✗/10) | 0 | 1 | 22.37 | 20.12..23.00 | 10.0 | 34.1 | 2 | 1.64 | 2835 |
| TT 85 | 28 | 30;28;30;28;30;28;30;27;30;28;30;28 (✗/12) | 0 | 6 | 39.29 | 31.49..31.53 | 19.8 | 49.0 | 2 | 2.45 | 4199 |
| FF 27 | 28 | 26;30;26;30;30;30;28;30;28;30;26 (✗/11) | 0 | 4 | 34.58 | 27.13..27.15 | 21.5 | 56.5 | 2 | 2.52 | 4336 |
| SS 27 | 28 | 28;27;28;28;30;30;30;30;30;30 (✗/10) | 0 | 1 | 26.29 | 24.43..24.95 | 7.1 | 25.4 | 2 | 1.40 | 2440 |
| VDD 1.71 −5% | 30 | 27;28;28;30;30;30;30;26;26 (✗/9) | 0 | 2 | 22.83 | 21.05..22.76 | 7.8 | 34.1 | 2 | 1.69 | 2743* |
| VDD 1.89 +5% | 28 | 28;28;26;29;28;28;30;28;30;28;28;28;28 (✗/13) | 0 | 6 | 38.97 | 32.78..32.85 | 15.9 | 75.2 | 2 | 2.59 | 4656* |
| tt_mm s1 | **30** | **30×11 (✓ STABLE/11)** | 0 | 2 | 30.39 | 25.32..25.54 | 16.7 | 36.9 | 2 | 1.83 | 3160 |
| tt_mm s2 | 30 | 27;28;30;30;30;30;30;28;28;29;26;29 (✗/12) | 0 | 1 | 30.56 | 26.10..30.49 | 14.6 | 50.4 | 2 | 2.04 | 3500 |
| tt_mm s3 | 29 | 29;28;29;26;27;28;29;30;28;27 (✗/10) | 0 | 4 | 31.58 | 25.38..25.59 | 19.6 | 44.7 | 2 | 2.05 | 3518 |
| tt_mm s4 | 28 | 23;23;27;26;26;28;30;30;29;26;28;30 (✗/12) | 0 | 1 | 32.01 | 28.81..33.96 | 10.0 | 48.1 | 2 | 2.17 | 3733 |
| tt_mm s5 | 27 | 28;28;28;28;27;27;28;28;28;28;25;28 (✗/12) | 0 | 1 | 30.58 | 27.54..29.50 | 10.0 | 41.9 | 2 | 2.08 | 3571 |

\* VDD-corrected whole-attempt energy (`whole_pJ_vddcorr`, meter branch
scaled by actual VDD); all other energies likewise whole-attempt
(`ps_wave.dat` current integral, 0–1.8 µs).

Notes:

- Higher `cap_code` always helped or tied (code 2 ≥ code 1 ≥ code 0 on `mis%`
  at 12/13 labels; FF is the exception, 19.5→21.5, i.e. trim slows REF but
  FF-array barely moves). The +2-step budget was exhausted everywhere without
  reaching lock — the gap needs ≈10–20 codes, not 2.
- `tt_mm s1 @ code 2` is the single DFF-stable optimum in the campaign
  (11/11 samples cut 30, `clock_window_covered=true`, full-rail clock
  −0.04…1.80 V) yet still `accepted=False` because only 2/16 rings sit within
  3% of ring 0 and 0/16 within 3% of REF. Stable DFF words without analog
  lock = phases hold on average while frequencies spread — exactly the
  failure mode a tapeout screen must reject.
- `crossing_max` (zero-crossing estimate, harmonic/phase-slip sensitive)
  exceeds the FFT `fmax` by 1.3–2.3× at hot/fast/high-VDD corners (up to
  75 MHz at VDD 1.89), flagging severe waveform distortion/phase-slip there;
  SS is cleanest (25.4 vs 24.9 MHz).

Direct comparison vs W1 external-`vref_bias` baseline (mission-stated, not
re-run here): W1 reported `30/30` + stable clocked DFFs on TT27 (13 & 31),
TT85 and FF27 at `vref_bias = 0.72 V`, with `±10 mV → 10–20% f_REF` razor
and SS + mm seeds 1,3,4,5 failing fixed-bias DFF stability. This work: zero
analog pin (sensitivity class eliminated by construction, §5), cuts 26–30
(competitive on pattern quality), but lock/DFF-stability closure is
*strictly worse* than W1 (0/13 accepted vs W1's TT/FF/TT85 pass) — the shared
spine moved the operating point instead of tracking it. The one genuine
improvement over W1 is `tt_mm s1`: DFF-stable optimum at a digital code
where W1's fixed-bias failed (though still analog-unlocked, so not
signoff-grade).

## 5. Sensitivity margin

**Analog bias sensitivity: structurally eliminated, experimentally
confirmed common-mode.** No `Vrefbias` source exists in the netlist
(`* Vrefbias removed…`; `Xref` on `vb`). The detector mirror self-biases
`vb`, and it demonstrably tracks PVT (measured `bias_post`, `v(vb)`):

| corner | vb_post (V) | f_REF (MHz) | f_arr (MHz) |
|---|---|---|---|
| TT27 1.8 V | 0.738 | 31.4–32.0 | 26.2–26.5 |
| TT −40 | 0.759 | 22.4–22.9 | 19.7–24.0 |
| TT 85 | 0.725 | 39.3–39.9 | 31.0–31.5 |
| FF27 | 0.714 | 34.6–35.2 | 27.1–28.2 |
| SS27 | 0.763 | 26.3–26.8 | 24.4–25.0 |
| VDD 1.71 | 0.726 | 22.8–23.4 | 21.0–22.8 |
| VDD 1.89 | 0.749 | 39.0–39.6 | 32.3–32.9 |
| tt_mm s1–s5 | 0.736–0.749 | 30.4–32.7 | 24.7–34.4 |

`vb` spans 0.714–0.763 V across PVT yet needs no external adjustment — the
`±10 mV` external-trim failure class cannot occur. **But** the data exposes
*why* sharing alone is insufficient: `vb = 0.738` here vs W1's `0.72` is
+18 mV of systematic offset, and with W1's own razor gain (≈9%/10 mV
inferred: +16% `f_REF` for +18 mV) that offset lands REF 16–18% fast at TT27.
Common-mode rejection requires matched `df/dvb` (bias *gain*) between REF
and array, not just a shared node — our passive matching equalized
capacitive load but not tail-current gain, so REF (uncoupled, higher-Q)
responds more to the same `vb` than the array does. Residual `mis%` after
sharing: 7–22% by corner.

**Digital trim sensitivity (measured):** TT27 cue13 `f_REF` code 0→1→2 =
31.97 → 31.65 → 31.37 → 30.80 → 30.02 MHz ≈ **−0.29 MHz/code ≈ −0.9%/code** (array band
unmoved at 26.2–26.5 MHz). Linear, monotonic, correct sign — but ≈19 codes
would be needed to close the 18% TT27 gap vs 7 available, and the corner
spread of the gap (7% SS … 22% FF/TT85) exceeds the full 0–14 fF trim range
(≈ −6.1% total). Trim gain is ≈2/3 of the `±1.5%/step` target — acceptable
as a fine knob, unusable as the centering knob.

**Tapeout margin statement:** analog-trim margin is infinite (no pin); the
binding constraint is centering: v1 needs ≈ +25–30 fF of *fixed* extra REF
loading (or equivalent bias-gain degeneration, §7) to bring code 3–4 to
mid-gap at TT27, after which the 3-bit bank covers corner residuals of
±2 codes. As taped here, the signoff margin is **negative at all corners**.

## 6. Extra probes (trim extremes + lock-pocket search)

`out/run_extra.sh`: TT27 cue13 at codes 4 and 7 (trim-slope extremes), plus
capture ON/OFF at 42/44 MHz × 1.2 Vpp (testing whether the lock pocket sits
just below the mandated 46 MHz edge, motivated by the 46 MHz near-miss).

**Trim linearity confirmed to full scale** (TT27 cue13, VDD 1.8):

| code | f_REF (MHz) | Δ/code (MHz) | cut | ring0/16 | f_arr (MHz) |
|---|---|---|---|---|---|
| 0 | 31.971 | — | 30 | 6 | 26.19..26.32 |
| 1 | 31.654 | −0.317 | 30 | 6 | 26.37..26.42 |
| 2 | 31.366 | −0.288 | 28 | 4 | 26.28..26.46 |
| 4 | 30.803 | −0.28 | 30 | 6 | 26.45..26.48 |
| 7 | 30.024 | −0.26 | 28 | 4 | 26.76..26.88 |

Monotonic, linear ≈ **−0.29 MHz/code ≈ −0.9%/code** over the full 0–14 fF
span (−6.1% total). Even at code 7 the TT27 gap is still 11.8%
(30.02 vs 26.8 MHz) — the recenter deficit is ≈3× the whole trim range.

**Lock pocket found just below the mandated box** (all 1.2 Vpp):

| coupling | f_drive | cut | ring0/16 | fmin..fmax | target/2 | status |
|---|---|---|---|---|---|---|
| ON | 42 MHz | 28 | 6 | 21.82..22.51 | 21.0 | NOLOCK |
| ON | **44 MHz** | **30** | **10** | **22.001..22.002** | 22.0 | **PART** |
| OFF | 42/44 MHz | 16 | 4 | ~27.4..29.2 | 21/22 | NOLOCK |

At 44 MHz the array collapses to an ultra-tight cluster (22.001–22.002 MHz,
spread 0.001 MHz — the tightest of the campaign) sitting exactly on
`f_drive/2`, with optimum cut 30/30 and 10/16 rings inside the 3% gate.
So the capture pocket **exists at ≈44 MHz** (edges between 42–44 below and
44–46 above, i.e. roughly ±3–5% at 1.2 Vpp), and the mandated 46–56 MHz box
sat entirely above it. The array's preferred under-drive frequency (~22 MHz)
is set by the strong `w=2 l=5` MIM coupling dragging `f0` down ~20%; the
pocket is where `f_drive/2` coincides with that dragged frequency. Full data
in `out/cap_extra/capture_map.csv` (4 rows).

## 7. Honest limits & what v2 must change

1. **v1 does not tape out.** 0/13 PVT labels accepted; 30/30 capture NOLOCK.
   The shared spine + 5-bleed + 2 fF-trim hypothesis is quantitatively
   insufficient (≈10–20 codes of gap vs 7 available).
2. **Root cause (measured):** systematic `vb` offset (+18 mV vs W1 0.72 V)
   × unmatched `df/dvb` gain (REF faster than array by 7–22% by corner).
   Fix in v2: (a) add ≈ +25–30 fF *fixed* matched loading on REF `rip/rin`
   (recenter code 3–4 to mid-gap at TT27); (b) degenerate REF tail gain
   (e.g. source-degeneration or β-ratio tweak) so `df/dvb` matches the
   coupled array; or (c) bias REF from a divided replica (`vb − Δ`) —
   still no external pin, but one more internal degree of freedom.
3. **`Ctrim` are ideal caps** selected at netlist time, not transistor-switched
   MIM layout; switch parasitics/leakage unmodeled. `NBLEED=5` matches the
   *average* (5.25) ON-edge bleed, not per-node degree (corners see 3, centers
   8) — a ±3-edge systematic the trim must also absorb.
4. **Capture map uses an ideal gated sine** into array tails, not the internal
   detector/quad-boost path; it bounds oscillator capture physics (here: the
   overdrive boundary), not closed-loop SHIL bandwidth. The mandated 46–56 MHz
   box appears to sit *above* the pocket; 42/44 MHz probes (§6) check this.
5. **Machine contention:** ~30 foreign `ngspice` processes ran concurrently
   (swap-exhausted host); one early self-track attempt was SIGTERM-killed and
   retried via `--resume`. All reported rows are completed `result.json` runs;
   runtimes, not results, were affected.
6. **Baseline comparison** leans on the mission's stated W1 numbers; dedicated
   W1 confirmatory re-runs were deprioritized under contention in favor of
   closing the self-track table (which then failed honestly — see above).
7. No layout/PEX for bleed/trim additions; LVS/RCX of modified REF loading is
   future work alongside the v2 recenter.

## 8. Deliverables

- `out/selftrack_tile4x4.py` — self-tracking netlist builder (shared `vb`,
  `Xbleed×5`, 3-bit `2/4/8 fF` bank, `--cap-code/--vdd/--corner`).
- `out/run_capture_map.py`, `out/run_pvt_signoff.py`, `out/run_all.sh`,
  `out/run_extra.sh`, `out/plot_capture.py` — all sweeps reproducible,
  `--resume`-safe, strictly sequential ngspice.
- `out/capture_map.csv` (30 rows) + `out/capture_map.png` — focused grid,
  plus `out/cap_extra/capture_map.csv` (42/44 MHz pocket probes).
- `out/pvt_signoff.csv` (39 rows) + `out/bias_summary.csv` + per-folder
  `result.json`/`nodes.csv`/`wave.txt`/`ps_wave.dat`/`log` — full signoff data.
- `REPORT.md` (this file).
