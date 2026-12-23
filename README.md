# kuramoto-sky130

coupled differential ring oscillators on sky130a, from phase-model python sims down to ngspice bsim4 testbenches and magic gds layouts.

the goal was to see what a real transistor-level kuramoto oscillator network can compute on sky130 (xor, max-cut, associative recall, timing/order detection, layered ring stacks) and honestly measure where it works vs where mismatch, layout parasitics, or plain digital logic beat it. everything here is simulation and layout verification, no silicon yet.

![sky130 gds cell library](visuals/gds_tapeout_library_showcase.png)
*some of the drc/lvs-clean sky130 blocks: 4-stage differential quadrature ring, mim-shil ring, signed gm coupler, programmable edge, phase-sense dff, spi config, and 2x2 tiles.*

[xor & rev-1 characterization](spice/rev1_characterization.md) · [16-node 4x4 tile](spice/tile4x4_results.md) · [gds layout status](layout/tapeout_swarm_master_report.md) · [rings vs digital](spice/comparisons/README.md) · [energy notes](VISION.md)

## hardware architecture

each oscillator is a 4-stage differential quadrature ring (`diff_ring_osc4_core`, I and Q outputs) running around ~20–35 MHz at 1.8 V on sky130a.

- **couplers (`coupler_gm_1way`, `rev1_edge.spice`):** reciprocal differential gm injectors that pull rings in-phase (`+K`), anti-phase (`-K`), or 90° apart (`+jK`). the writable 2-bit transistor edge stores `00` (off), `01` (`+K`), `10` (`-K`), and `11` (`+jK`) in a tiny 2-ff shift register; across `-40°C`, `27°C`, `85°C`, and a mismatch draw, worst phase error was 2.85°.
- **shil (`physical_shil.spice`, `mim_ring_osc4`):** subharmonic injection locking at 2f through a 2×6 µm sky130 mim cap on each delay cell tail, driven by an on-chip full-wave I/Q detector (`ps_det2f`) and buffer (`ps_quad_buf`) with a shared poly-resistor bias mirror.
- **readout & config (`phase_io.spice`, `phase_sense_dff_v2`, `spi_config_112b_v2`):** quadrature-clocked differential phase-sense dffs that sample ring phase relative to a reference ring, plus serial shift registers for edge weights and readout.

## what actually worked in ngspice

- **same-die sequential xor ([rev1_characterization.md](spice/rev1_characterization.md)):** with fixed physical ac-mim shil, 2× coupler tails, dedicated input buffer, transmission-gate muxes, and a clocked output dff, all four inputs (`00`, `01`, `10`, `11`) pass in both forward and reverse orders at `-40°C`, `27°C`, and `85°C` at nominal tt (248/248 sampled bits right, 2.41–3.17 nJ per 4-input sequence).
- **16-node 4×4 king's graph tile ([tile4x4_results.md](spice/tile4x4_results.md)):** 16 data rings + 42 programmable edges + master ref. at nominal `27°C` tt it recovers stored 4×4 images (16/16 pixels) and hits the exact 30/30 max-cut optimum across 16 clocked physical dffs (2.49–2.92 nJ per 1.8 µs solve with tuned behavioral shil).
- **three-ring arrival order ([spice/comparisons/README.md](spice/comparisons/README.md)):** three repelling rings (`-K` loop) settle into an evenly spaced 120° rhythm (`A-B-C` vs `A-C-B`) that depends on start order; moving only ring C's start flips the stored A–B bit, and cutting one link kills the effect.
- **4-layer ring stack ([inference.html#four](inference.html#four), [kuramoto_flow.mp4](visuals/kuramoto_flow.mp4)):** trained coupled ring stacks on [mnist-1d](sim/mnist1d/README.md) reach 55.28% (outward-only from start) vs 52.26% (with feedback) on the 1,000 test digits, and let you trace how far phase signals actually propagate across layers.

## what broke (and why digital still wins)

- **mismatch & degree skew:** on the 4×4 tile, corners have degree 3 (23.25 MHz) while interiors have degree 8 (20.85 MHz), and local transistor mismatch (`tt_mm`) knocks nodes below the analog phase-margin gate even when dff signs still land on 30/30. with physical ac-mim shil on 16 nodes, cuts hit 28–30/30 but only 2–8/16 nodes cleared the strict analog phase gate.
- **4×4 top-level gds ([tapeout_swarm_master_report.md](layout/tapeout_swarm_master_report.md)):** 29 smaller sky130 gds blocks (rings, mim rings, couplers, edges, dffs, spi, readout, xor core, 2×2 local tiles) pass 0 magic drc errors and clean netgen lvs (58/58 flat + hierarchical). both 4×4 top-level assemblies failed integration and should not be taped out.
- **energy vs plain digital ([VISION.md](VISION.md), [spice/comparisons/README.md](spice/comparisons/README.md)):** on the 3-ring order test, the coupled loop burned ~280 pJ and got 6/7 right under mismatch vs 0.229 pJ and 7/7 for three flip-flops and a vote. on the 2-ring voltage comparison, the rings burned 84.5 pJ vs 0.160 pJ for a strongarm latch.

## run it

python phase-model tests need python 3.12 + numpy (no eda tools):

```sh
python3 -m unittest discover -s sim
uv run --no-project --python 3.12 --with numpy==2.3.5 sim/oscillator_fabric.py
```

transistor-level runs need `ngspice` and sky130a (`PDK_ROOT` pointing at your volare sky130a install, see [setup notes](layout/clock/README.md#repeat-the-experiment)):

```sh
python3 spice/run_sky130.py --bench xor_9osc
python3 spice/run_rev1_edge.py
python3 spice/run_tile4x4.py --task cut --amplitude 0.17 --offset 0.065
python3 spice/triangle.py
```

## what lives here

- `spice/` - sky130 ngspice decks, coupled oscillator testbenches (`tb_*.spice`, `cells.spice`, `physical_shil.spice`, `phase_io.spice`, `rev1_edge.spice`), runners, mismatch sweeps, and [ring vs digital benchmarks](spice/comparisons/README.md).
- `layout/` - magic tcl layout generators, 29 drc/lvs-clean sky130 gds cells, netgen lvs references, pex netlists, [clock speed-memory ring](layout/clock/README.md), and [layout verification reports](layout/tapeout_swarm_master_report.md).
- `sim/` - kuramoto phase-fabric simulator (`oscillator_fabric.py`), associative recall, 4-layer ring stack training (`learn.py`, `arrival.py`), placement bounds, and ring holdover tracking.
- `visuals/` - scripts and renders for gds layouts, xor schematics/waveforms, and the [4-layer kuramoto flow video](visuals/kuramoto_flow.mp4).
- `vision.html`, `inference.html` - browser demos for [ring speed memory](vision.html#memory), [oscillator picture recall](vision.html), and the [4-layer ring stack](inference.html#four).
