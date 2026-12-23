"""Launch a 50-agent OpenCode swarm (muse-spark-1.3-contributor) to debug and
harden the 16-oscillator (4x4 King's graph, 42-edge) SKY130A network for tapeout.

Safety & isolation:
  - Bounded concurrency (default 6 workers on 12-core / 15 GiB RAM host) to avoid OOM.
  - Each agent runs in its own isolated copy /tmp/swarm50/work/agent_XX so agents
    never corrupt each other or the main repo.
  - Uses `opencode run -m opencode-go/muse-spark-1.3-contributor --archived --auto`.
  - Produces per-agent logs, REPORT.md, status JSON, and a consolidated master report.
"""

import argparse
import concurrent.futures
import json
import os
import shutil
import subprocess
import time
from pathlib import Path
from typing import TypedDict

REPO = Path(__file__).resolve().parent.parent
SWARM_ROOT = Path("/tmp/swarm50")
MODEL = "opencode-go/muse-spark-1.3-contributor"


class Mission(TypedDict):
    id:int
    slug:str
    track:str
    prompt:str

class Report(TypedDict):
    id:int
    slug:str
    track:str
    status:str
    rc:int
    seconds:float
    has_report:bool
    report_path:str
    log_path:str
    tail:str

def build_missions() -> list[Mission]:
    """50 distinct, non-overlapping hardware debugging & tapeout-GDS missions for the 4x4 (16-node) tile."""
    missions = [
        # === TRACK 1: DEGREE BALANCE & PRE-SHIL FREQUENCY MATCHING (Agents 01-08) ===
        (1, "degree_dummy_padding", "T1-Freq",
         "Inspect spice/run_tile4x4.py and spice/tile4x4_results.md: degree-3 corners run at 23.25 MHz, degree-5 edges at 21.98 MHz, degree-8 interiors at 20.85 MHz. Test adding dummy OFF couplers (or exact matched capacitive load) to pad EVERY node in the 4x4 King's graph to constant total degree=8 in your local workspace, run ngspice-47 on SKY130A TT 27C, and report pre-SHIL f_min/f_max spread before vs after."),
        (2, "active_bleed_compensation", "T1-Freq",
         "In spice/cells.spice and spice/run_tile4x4.py, enabling all 42 -K couplers pulls all 16 rings down to 18.44 MHz because active couplers bleed DC tail current from Stage 4 while Xref has no active coupler bleed. Measure exact Stage-4 DC bleed current on degree-3, degree-5, degree-8 nodes vs Xref in ngspice SKY130A and propose/test a constant-bleed or coupler_ref_match fix."),
        (3, "coupler_tail_scale_cut", "T1-Freq",
         "Sweep coupler tail scale (0.5x, 0.75x, 1.0x, 1.25x, 1.5x) on the 16-node Max-Cut bench (spice/run_tile4x4.py --task cut, TT 27C) in your isolated dir. Report cut score, qualified nodes, f_ref vs f_array, AC swing, and VDD energy for each scale."),
        (4, "coupler_wgm_ratio", "T1-Freq",
         "Test varying coupler differential-pair w_gm (0.5u, 0.8u, 1.2u) at fixed w_tail on the 16-node Max-Cut tile (TT 27C). Measure whether higher gm/I_tail widens locking tongue without increasing Stage-4 DC droop."),
        (5, "ref_fanout_isolation", "T1-Freq",
         "In spice/tile4x4_results.md, the reference I buffer drives reset switches on all 16 rings while Q has zero reset fan-out. Simulate and measure exact I/Q phase and amplitude skew at Xref/Xbuf_i/Xbuf_q in the 16-node tile, and test adding dummy reset-switch load to Q or splitting into 4 quadrant I buffers."),
        (6, "coupling_ramp_timing", "T1-Freq",
         "Audit coupling ramp (201..210 ns) and SHIL ramp (500..700 ns) in spice/run_tile4x4.py on 16-node Max-Cut. Test slower adiabatic SHIL ramp (e.g. 500..1100 ns) and longer free-relaxation pre-SHIL window on TT 27C and tt_mm seed 1. Report cut quality and qualified node count."),
        (7, "stage_cload_sensitivity", "T1-Freq",
         "In spice/cells.spice, diff_ring_osc4 uses c_load=18f per stage, while our real v0.2 PEX delay cell has ~12fF internal and ~3-15fF local neighbor wiring. Sweep c_load (10f, 14f, 18f, 24f) on the 16-node Max-Cut tile to test sensitivity to real post-layout capacitance."),
        (8, "shortcut_edge_43_debug", "T1-Freq",
         "In spice/tile4x4_results.md, adding the 43rd shortcut edge (0,15) raised exact optimum to 31, but baseline only got 27/31 with 2/16 qualified. Debug why the (0,15) shortcut degraded qualification on SKY130A and test fixes (e.g. symmetric corner shortcuts or tuned SHIL/coupling)."),

        # === TRACK 2: PHYSICAL AC-MIM SHIL CLOSURE AT 16 NODES (Agents 09-18) ===
        (9, "acshil_quadrant_repeaters", "T2-SHIL",
         "In spice/physical_shil_results.md, a single ps_acshil driver drooped to 0.226 V on the 16-node tile with 2x6um MIM caps (only 28/30 cut, 4/16 readable). Design and simulate 4 distributed quadrant SHIL repeaters (each driving 4 rings = 16 MIM caps) in your local workspace on 16-node Max-Cut at 27C TT. Report driver Vpp, cut, qualified nodes, and total VDD energy."),
        (10, "acshil_mim_length_sweep", "T2-SHIL",
         "Using spice/physical_shil_run.py --task cut --mode ac --boost, sweep MIM capacitor length (l=2, 3, 4, 5, 6 um at w=2 um) at 27C TT. Measure loaded driver Vpp, injection RMS current, cut score, qualified nodes, and VDD energy to find the sweet spot between locking strength and capacitive loading."),
        (11, "acshil_cold_hot_sweep", "T2-SHIL",
         "Test the best physical AC-MIM 16-node Max-Cut configuration (with --boost and/or quadrant repeaters) across all three temperatures (-40C, 27C, 85C) at nominal TT with ZERO per-temperature trim. Report cut, qualified nodes, tail currents, and energy."),
        (12, "acshil_phase_alignment", "T2-SHIL",
         "Audit the phase delay through ps_acshil (peak detectors -> diff amp -> NAND -> inverter/boost chain -> MIM caps) on the 16-node tile at 27C and -40C. Measure exact phase lag of v(injection) relative to 2*theta_REF and test whether adding/removing delay stages or swapping I/Q fixes locking polarity and margin."),
        (13, "acshil_ref_dummy_match", "T2-SHIL",
         "Check whether grounded dummy MIM caps on Xref inside physical_shil_run.py properly track the effective AC loading of driven MIM caps on the 16 array rings across -40/27/85C. Measure f_ref vs f_array (pre-SHIL and post-SHIL) and quantify any residual frequency pull."),
        (14, "acshil_bias_resistor_pv", "T2-SHIL",
         "Audit the 176um SKY130 high-poly bias resistor + PMOS/NMOS mirror in spice/physical_shil.spice across ff/ss/sf/fs corners and -40/27/85C. Measure Vbias, I_tail, and f_ref variation, and check if a PTAT/CTAT or constant-gm bias mirror improves corner stability for the 16-node tile."),
        (15, "acshil_tail_rectification_audit", "T2-SHIL",
         "Measure exact Stage-4 tail current (pre-SHIL vs post-SHIL) on nodes 0 (corner), 1 (edge), and 5 (interior) in the 16-node AC-MIM tile at -40C, 27C, and 85C. Confirm whether AC-MIM eliminates Jensen rectification at all three degree classes or if transient bias shift remains."),
        (16, "acshil_shil_enable_glitch", "T2-SHIL",
         "Inspect the SHIL enable transition (Venv 0 -> 1.8V at 500..700ns) in physical_shil.spice on the 16-node tile. Check if the NAND gate causes an abrupt step/kick instead of a smooth adiabatic ramp, and test an analog current-starved ramp driver to smooth SHIL turn-on."),
        (17, "acshil_coupler_scale_16node", "T2-SHIL",
         "Test coupler_scale (0.75, 1.0, 1.5, 2.0) combined with physical AC-MIM SHIL (--mode ac --boost) on the 16-node Max-Cut tile at 27C TT. Find whether weaker or stronger couplers maximize qualified nodes under physical AC-MIM drive."),
        (18, "acshil_power_breakdown", "T2-SHIL",
         "Insert zero-volt current probes in your local copy of the 16-node AC-MIM tile to break down total VDD power and energy into exact percentages: Xref, 16 rings, 42 dual-bank couplers, isolation buffers, ps_acshil + boost drivers, and 16 physical DFFs."),

        # === TRACK 3: PVT CORNERS & MULTI-SEED MISMATCH YIELD (Agents 19-26) ===
        (19, "pvt_ff_ss_cut_16node", "T3-PVT",
         "Run the 16-node Max-Cut bench (spice/run_tile4x4.py --task cut --amplitude 0.17 --offset 0.065) across FF and SS corners at 27C (and -40C/85C if time allows) by modifying section in your isolated copy. Report cut score, qualified nodes, frequencies, and failure mechanisms."),
        (20, "pvt_sf_fs_cut_16node", "T3-PVT",
         "Run the 16-node Max-Cut bench across SF and FS skewed corners at 27C in your isolated copy. Check whether skewed NMOS/PMOS ratio shifts differential swing, common mode, or I/Q quadrature, and report exact metrics."),
        (21, "vdd_supply_margin_16node", "T3-PVT",
         "Test +/-10% VDD supply variation (1.62V, 1.80V, 1.98V) on the 16-node tile (Max-Cut + recall) at 27C TT in your isolated copy. Measure how supply droop/overshoot affects frequency, swing, and qualified node count."),
        (22, "tt_mm_seeds_1_to_5_cut", "T3-PVT",
         "Run 16-node Max-Cut under tt_mm local mismatch for seeds 1, 2, 3, 4, 5 at 27C using the tuned settings (amplitude 0.17, offset 0.065, plus clocked DFFs). Report exact per-seed cut score, DFF stability, and which exact nodes fail the analog phase-margin gate."),
        (23, "tt_mm_seeds_6_to_10_cut", "T3-PVT",
         "Run 16-node Max-Cut under tt_mm local mismatch for fresh held-out seeds 6, 7, 8, 9, 10 at 27C. Correlate per-node failure rate with node degree (3 vs 5 vs 8) and pre-SHIL frequency offset."),
        (24, "pelgrom_sizing_16node", "T3-PVT",
         "Analyze why tt_mm seed 1 gave 30/30 cut on DFFs but only 1-3/16 qualified nodes. Test scaling Xtail length/width (e.g. w=3.6 l=1.2 or w=4.8 l=1.6 keeping W/L=3 constant for 1.5x-2x Pelgrom area) on tt_mm seeds 1-3 and measure improvement in qualified node count and energy cost."),
        (25, "cue_seed_robustness_16node", "T3-PVT",
         "Test 8 different initial cue partitions (cue_seed = 1, 7, 13, 21, 31, 42, 77, 99) on 16-node Max-Cut at 27C TT (and tt_mm seed 1) to verify the tile does not only work on cue_seed 13 and 31."),
        (26, "acshil_tt_mm_yield", "T3-PVT",
         "Run tt_mm mismatch seeds 1, 2, 3 on the physical AC-MIM 16-node tile (physical_shil_run.py --task cut --mode ac --boost) in your isolated copy. Compare DFF cut score and analog phase-margin qualification against behavioral SHIL."),

        # === TRACK 4: READOUT, CLOCKING, SERIAL CONFIG & WORKLOADS (Agents 27-34) ===
        (27, "dff_clock_fanout_ring0", "T4-IO",
         "In spice/tile_clocked.py, all 16 physical SKY130A DFFs are clocked from Ring 0. Measure exact capacitive loading and frequency/phase pulling of 16 DFF clock inputs on Ring 0 across TT/FF/SS and -40/27/85C, and design/test a buffered 2-stage clock distribution tree."),
        (28, "dff_setup_hold_corners", "T4-IO",
         "Run spice/phase_io_bench.py (or extend it in your isolated copy) across FF/SS/SF/FS and -40/27/85C to verify phase_readout DFF setup/hold window, metastability margin, and worst-case phase error when sampling a 16-node array."),
        (29, "rev1_edge_42_serial_chain", "T4-IO",
         "Inspect spice/rev1_edge.spice (2-bit writable serial shift register edge). Calculate and simulate a 42-edge (84-bit) serial scan chain programming time, shift-clock hold-time margin across FF/SS/-40/85C, static leakage power, and total transistor count for the 16-node tile."),
        (30, "rev1_edge_jk_quadrature_16node", "T4-IO",
         "Audit how spice/rev1_edge.spice wires code 11 (+jK quadrature coupling) and check if any subtle polarity swap, leakage path, or capacitance mismatch exists across all 4 codes (00, 01, 10, 11) across PVT."),
        (31, "recall_3pattern_basin_fix", "T4-Workloads",
         "In spice/connected_recall_results.json, 3-pattern connected recall (vstripes/hstripes/quad_chk, 42/42 nonzero edges) scored 16/16, 8/16, 16/16 because hstripes (+1 Ising margin) slipped into ~quad_chk (+3 margin). Search for a 3-pattern connected 4x4 set with balanced min margin >= +2 (or test cue-strength/SHIL ramp) and verify in ngspice."),
        (32, "weighted_spin_glass_16node", "T4-Workloads",
         "Test a frustrated +/-1 spin-glass / 2D Ising denoising workload (random 50/50 +K/-K edges on the 42-edge 4x4 King's graph) in ngspice using run_tile4x4.py. Compare achieved Ising energy vs exact ground state across 3 random instances."),
        (33, "akorn_binding_demo_16node", "T4-Workloads",
         "Design a clean 4x4 (16-node) two-object segmentation / binding test (+K within object A and within object B, -K across boundary) on the SKY130A 4x4 tile and verify in ngspice that all 16 physical DFFs cleanly segment the two objects in phase (0 deg vs 180 deg)."),
        (34, "startup_no_ic_16node", "T4-IO",
         "Audit spice/tb_tile4x4.spice and run_tile4x4.py for any .ic statements or ideal voltage sources. Test cold power-up (VDD ramping 0 -> 1.8V over 20ns with ZERO internal .ic statements) on the 16-node tile and verify reliable startup of Xref and all 16 rings."),

        # === TRACK 5: LOCAL-MESH 4x4 LAYOUT ARCHITECTURE & PARASITICS (Agents 35-42) ===
        (35, "floorplan_4x4_tiny_tapeout", "T5-Layout",
         "Compute exact physical area, aspect ratio, and Tiny Tapeout SKY130 tile budget (2x2=320x200um, 3x2=480x200um, 4x2=640x200um, 4x4=640x400um) for the complete 16-node 4x4 King's graph: 16 v0.2 rings (48x16um each) + 42 local programmable edges + Xref + 4 quadrant ps_acshil + 16 DFFs + SPI config chain. Produce an exact coordinate floorplan table."),
        (36, "local_mesh_wire_parasitics", "T5-Layout",
         "Compare our failed central-bus XOR parasitics (layout/gds_core_verification.md: 107 fF, 5.8 fF crosstalk) against a 2D abutted 4x4 local-mesh floorplan where each oscillator only connects to its 8 King's-graph neighbors over <20um wires. Calculate exact M3/M4 capacitance and crosstalk budgets with grounded VSS shields."),
        (37, "power_grid_ir_drop_16node", "T5-Layout",
         "Calculate worst-case DC + peak dynamic switching current for the 16-node tile (16 rings + 42 couplers + 4 SHIL drivers + 16 DFFs, ~1.5-2.5 mA DC, higher peak AC) and design the SKY130A Metal4/Metal5 power mesh (stripes, widths, via arrays) so VDD/VSS IR drop stays < 5 mV across all 16 oscillators."),
        (38, "substrate_guard_rings_dnw", "T5-Layout",
         "Design the SKY130A substrate isolation strategy for the 16-node oscillator array (P-sub tap guard rings around every ring, deep-N-well / isolated P-well rules in sky130A, separation between noisy digital SPI/DFFs and sensitive analog rings/ps_acshil) citing exact SKY130A DRC rules."),
        (39, "mim_cap_array_layout_plan", "T5-Layout",
         "Inspect SKY130A MIM capacitor rules (sky130_fd_pr__cap_mim_m3_1, m3/m4/m5 layers, min spacing, via3/via4 enclosure) in ~/.volare/sky130A/libs.tech/magic/sky130A.tech. Design the exact physical placement of 64+ 2x6um MIM caps (4 per ring x 16 rings + Xref dummies) over the 4x4 array without blocking signal routing."),
        (40, "antenna_and_density_rules", "T5-Layout",
         "Audit layout/build_sky130_gds.tcl, layout/build_kuramoto_xor_chip.tcl, and the planned 4x4 tile against SKY130A antenna rules (poly/met1/met2/met3/met4 gate-area ratios), met3/met4 min area (0.24 um^2), and local metal/poly density requirements for tapeout."),
        (41, "spi_digital_wrapper_spec", "T5-Layout",
         "Design the exact pinout and lightweight digital control FSM / SPI shift-register wrapper for a Tiny Tapeout SKY130 16-node tile (24-pin TT interface: ui_in[7:0], uo_out[7:0], uio[7:0], ua[7:0] analog pins for bias/debug), covering 84-bit edge config, 16-bit cue load, reset/SHIL sequencing, and 16-bit DFF readout."),
        (42, "v03_xor_bus_shield_audit", "T5-Layout",
         "Read layout/gds_core_verification.md and layout/build_kuramoto_xor_chip.tcl. Specify the exact coordinate changes needed to add grounded VSS shields between differential M4 rails, trim M4 rail spans, isolate Xref.vshil=VSS, and buffer Xref internally so the smaller XOR macro ALSO passes 4/4 pin-level GDS PEX."),

        # === TRACK 6: REAL MAGIC GDS PROTOTYPE BUILDERS & SIGN-OFF AUDITORS (Agents 43-50) ===
        (43, "gds_build_rst_pi2_cell", "T6-GDS",
         "Using Magic (~/.local/bin/magic) and Netgen (~/.local/bin/netgen) with PDK_ROOT=~/.volare in your isolated dir, write a Tcl generator for the quadrature reset transmission-gate cell (rst_pi2_cell: 2x NFET 2.0/0.25 + 2x PFET 4.0/0.25 from spice/cells.spice), run drc(full) to 0 errors, and pass Netgen LVS. Save Tcl + results in REPORT.md."),
        (44, "gds_build_phase_mux_cell", "T6-GDS",
         "Using Magic + Netgen in your isolated dir, write a Tcl generator for phase_mux (from spice/phase_io.spice), verify 0 Magic drc(full) errors and Netgen LVS pass, and report exact bounding box and extracted parasitic capacitance."),
        (45, "gds_build_phase_readout_dff", "T6-GDS",
         "Using Magic + Netgen in your isolated dir, inspect phase_sense and phase_readout in spice/phase_io.spice, write a Magic Tcl generator for phase_sense (and phase_readout if feasible), verify 0 Magic drc(full) errors and Netgen LVS pass, and extract PEX."),
        (46, "gds_build_mim_shil_delay_cell", "T6-GDS",
         "Take layout/build_sky130_gds.tcl (v0.2 abutted diff_delay_cell) in your isolated dir and replace Xshil with a real SKY130A 2x6um MIM capacitor (sky130_fd_pr__cap_mim_m3_1) connected to the TAIL node! Verify 0 Magic drc(full) errors, Netgen LVS, and simulate extracted diff_ring_osc4 PEX in ngspice."),
        (47, "gds_build_tile2x2_local_mesh", "T6-GDS",
         "In your isolated dir, write a Magic Tcl script tiling a 2x2 (4-oscillator, 6-edge) local-mesh sub-tile using v0.2 diff_ring_osc4_core + local neighbor-only coupler_gm_1way cells (NO central M4 bus, <15um local wires, grounded VSS shields). Run Magic drc(full), Netgen LVS, and report extracted node capacitances vs our old 107 fF XOR bus!"),
        (48, "audit_ideal_sources_and_cheating", "T6-Audit",
         "Adversarially audit ALL spice/*.spice and spice/*.py files for the 16-node tile (tb_tile4x4.spice, run_tile4x4.py, tile_clocked.py, physical_shil.spice, physical_shil_run.py, rev1_edge.spice, phase_io.spice). List EVERY remaining ideal behavioral B-source, ideal voltage source, missing VDD energy meter, or unphysical assumption that must be replaced by real transistors before tapeout."),
        (49, "audit_sky130_drc_lvs_gaps", "T6-Audit",
         "Adversarially audit ALL layout/*.tcl, layout/ref*.spice, and layout/*.out files. Check whether any Magic extraction options, floating wells, missing well taps, missing substrate ties, unverified subcells, or LVS property tolerances could pass locally but fail SkyWater / Tiny Tapeout precheck (KLayout MR-DRC / Magic DRC / Netgen LVS)."),
        (50, "audit_tapeout_checklist_signoff", "T6-Audit",
         "Review STUDY_GUIDE.md, spice/rev1_characterization.md, spice/tile4x4_results.md, spice/physical_shil_results.md, and layout/gds_core_verification.md. Produce a ruthless, tapeout-engineer go/no-go checklist for the 16-node SKY130A tile: list every blocker ranked by severity (P0 tapeout-killer, P1 yield-killer, P2 nice-to-have) and the exact minimum verification matrix required to sign off GDSII."),
    ]
    return [
        {"id": i, "slug": slug, "track": track, "prompt": prompt}
        for i, slug, track, prompt in missions
    ]


def setup_agent_workspace(agent_id: int) -> Path:
    wdir = SWARM_ROOT / "work" / f"agent_{agent_id:02d}"
    if wdir.exists():
        shutil.rmtree(wdir)
    wdir.mkdir(parents=True, exist_ok=True)
    for sub in ("sim", "spice", "layout"):
        shutil.copytree(REPO / sub, wdir / sub, dirs_exist_ok=True)
    for fname in ("STUDY_GUIDE.md", "VISION.md", "README.md"):
        if (REPO / fname).exists():
            shutil.copy2(REPO / fname, wdir / fname)
    (wdir / "out").mkdir(exist_ok=True)
    return wdir


def run_agent(mission:Mission, timeout_s:int) -> Report:
    aid = mission["id"]
    slug = mission["slug"]
    track = mission["track"]
    wdir = setup_agent_workspace(aid)
    t0 = time.time()

    full_prompt = (
        f"You are Swarm Agent #{aid:02d} ({track}: {slug}) debugging the 16-oscillator "
        f"(4x4 King's graph, 42-edge) SKY130A Kuramoto oscillator network for tapeout-ready GDS.\n\n"
        f"STRICT RULES:\n"
        f"1. Work ONLY inside your current isolated working directory ({wdir}). NEVER modify files in {REPO}.\n"
        f"2. Tools available locally: ngspice (ngspice-47), ~/.local/bin/magic (Magic 8.3), "
        f"~/.local/bin/netgen (Netgen 1.5), PDK_ROOT=~/.volare (official sky130A), "
        f"python3 (with numpy/matplotlib).\n"
        f"3. Be brutally honest and quantitative. Run real commands/simulations/Magic/Netgen whenever possible; "
        f"never fabricate numbers. If something fails, report the exact failure mode and numbers.\n"
        f"4. Write your complete structured findings (with exact numbers, commands run, pass/fail status, "
        f"and concrete tapeout fixes) to REPORT.md in your working directory, and end your final response "
        f"with a 5-line executive summary.\n\n"
        f"MISSION:\n{mission['prompt']}"
    )

    cmd = [
        "opencode",
        "run",
        "-m", MODEL,
        "--archived",
        "--auto",
        "--title", f"swarm50-{aid:02d}-{slug}",
        full_prompt,
    ]
    log_path = SWARM_ROOT / "logs" / f"agent_{aid:02d}_{slug}.log"
    log_path.parent.mkdir(parents=True, exist_ok=True)

    status = "ok"
    rc = -1
    stdout_tail = ""
    try:
        proc = subprocess.run(
            cmd,
            cwd=wdir,
            capture_output=True,
            text=True,
            timeout=timeout_s,
            env={**os.environ, "PDK_ROOT": str(Path.home() / ".volare")},
        )
        rc = proc.returncode
        log_path.write_text(
            f"=== CMD ===\n{' '.join(cmd[:8])}\n=== STDOUT ===\n{proc.stdout}\n=== STDERR ===\n{proc.stderr}\n"
        )
        if rc != 0:
            status = f"exit_{rc}"
        stdout_tail = "\n".join(proc.stdout.strip().splitlines()[-12:])
    except subprocess.TimeoutExpired as exc:
        status = "timeout"
        out_txt = (exc.stdout or "") if isinstance(exc.stdout, str) else (exc.stdout or b"").decode(errors="replace")
        err_txt = (exc.stderr or "") if isinstance(exc.stderr, str) else (exc.stderr or b"").decode(errors="replace")
        log_path.write_text(f"=== TIMEOUT ({timeout_s}s) ===\n=== STDOUT ===\n{out_txt}\n=== STDERR ===\n{err_txt}\n")
        stdout_tail = "\n".join(out_txt.strip().splitlines()[-12:])
    except Exception as exc:
        status = f"error:{type(exc).__name__}"
        log_path.write_text(f"=== EXCEPTION ===\n{exc!r}\n")

    dt = round(time.time() - t0, 1)
    report_path = wdir / "REPORT.md"
    has_report = report_path.exists() and report_path.stat().st_size > 40
    # Fallback: if agent printed report to stdout instead of writing REPORT.md, capture stdout
    if not has_report and log_path.exists():
        raw = log_path.read_text()
        if "=== STDOUT ===" in raw:
            body = raw.split("=== STDOUT ===", 1)[1].split("=== STDERR ===", 1)[0].strip()
            if len(body) > 80:
                report_path.write_text(f"# Agent {aid:02d} ({slug}) — Captured Output\n\n{body}\n")
                has_report = True

    rec:Report = {
        "id": aid,
        "slug": slug,
        "track": track,
        "status": status,
        "rc": rc,
        "seconds": dt,
        "has_report": has_report,
        "report_path": str(report_path),
        "log_path": str(log_path),
        "tail": stdout_tail,
    }
    with (SWARM_ROOT / "progress.log").open("a") as f:
        f.write(f"[{time.strftime('%H:%M:%S')}] Agent {aid:02d} ({track}/{slug}): {status} in {dt}s (report={has_report})\n")
    return rec


def compile_master_report(results: list[Report], out_md: Path) -> None:
    results_sorted = sorted(results, key=lambda r: r["id"])
    ok_cnt = sum(1 for r in results_sorted if r["status"] == "ok")
    rep_cnt = sum(1 for r in results_sorted if r["has_report"])
    lines = [
        "# 50-Agent OpenCode Swarm Report (`opencode-go/muse-spark-1.3-contributor`) — 16-Node `4×4` SKY130A Tapeout Debug",
        "",
        f"- **Model:** `{MODEL}`",
        f"- **Total Agents:** `{len(results_sorted)}` | **Clean Exit (`rc=0`):** `{ok_cnt}` | **Reports Captured:** `{rep_cnt}`",
        f"- **Raw isolated workspaces & logs:** `{SWARM_ROOT}`",
        "",
        "## Agent Ledger",
        "",
        "| # | Track | Mission | Status | Time (s) | Report |",
        "|---:|---|---|---|---:|---|",
    ]
    for r in results_sorted:
        lines.append(
            f"| {r['id']:02d} | {r['track']} | `{r['slug']}` | `{r['status']}` | {r['seconds']} | `{r['report_path']}` |"
        )
    lines.append("")
    lines.append("## Per-Agent Findings")
    lines.append("")
    for r in results_sorted:
        lines.append(f"### Agent {r['id']:02d} — {r['track']} / `{r['slug']}` (`{r['status']}`, {r['seconds']}s)")
        rp = Path(r["report_path"])
        if rp.exists():
            txt = rp.read_text(errors="replace").strip()
            # Keep consolidated report readable (cap huge raw logs at 3500 chars per agent; full file linked)
            if len(txt) > 3500:
                txt = txt[:3500] + f"\n\n*(truncated — full report at `{rp}`)*"
            lines.append(txt)
        else:
            lines.append(f"*(No REPORT.md written; tail of stdout)*\n```\n{r['tail']}\n```")
        lines.append("")
    out_md.write_text("\n".join(lines))


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--concurrency", type=int, default=6)
    p.add_argument("--timeout", type=int, default=240)
    p.add_argument("--limit", type=int, default=50)
    args = p.parse_args()

    SWARM_ROOT.mkdir(parents=True, exist_ok=True)
    (SWARM_ROOT / "progress.log").write_text(
        f"=== Swarm50 started at {time.strftime('%Y-%m-%d %H:%M:%S')} | model={MODEL} | concurrency={args.concurrency} | timeout={args.timeout}s ===\n"
    )
    missions = build_missions()[: args.limit]
    results = []
    t_start = time.time()

    with concurrent.futures.ThreadPoolExecutor(max_workers=args.concurrency) as ex:
        futs = {ex.submit(run_agent, m, args.timeout): m for m in missions}
        for fut in concurrent.futures.as_completed(futs):
            rec = fut.result()
            results.append(rec)
            (SWARM_ROOT / "results.json").write_text(json.dumps(sorted(results, key=lambda r: r["id"]), indent=2))
            done = len(results)
            ok = sum(1 for r in results if r["status"] == "ok")
            print(f"[{done:02d}/{len(missions)}] Agent {rec['id']:02d} ({rec['track']}/{rec['slug']}): {rec['status']} ({rec['seconds']}s) | ok={ok}", flush=True)

    out_md = REPO / "layout" / "swarm50_tile4x4_report.md"
    compile_master_report(results, out_md)
    total_s = round(time.time() - t_start, 1)
    print(f"=== SWARM COMPLETE: {len(results)} agents in {total_s}s | master report: {out_md} ===", flush=True)


if __name__ == "__main__":
    main()
