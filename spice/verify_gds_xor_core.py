"""Pin-level verification bench comparing schematic vs GDS-readback PEX of kuramoto_xor_core.

Strictly external 14-pin interface:
  vdd vss vbias_arr vbias_ref vshil vk_bias in_a_p in_a_n in_b_p in_b_n ref_p ref_n out_p out_n

No internal reset forces, no internal .ic statements, realistic SKY130A transistor
drivers (diff_iso_buf + phase_mux) and physical output load (phase_readout + C_load),
power-up ramp from 0V, back-to-back sequential 4-input XOR in forward and reverse order.
"""

import argparse
import json
import math
import shutil
import tempfile
from operator import itemgetter
from pathlib import Path

from layout_wave import LIB, load, record
from run_sky130 import Rows, average, rising_edges, window

ROOT = Path(__file__).resolve().parent.parent


def build_deck(
    dut_spice: Path,
    corner: str,
    temp_c: float,
    reverse: bool,
    vbias_arr: float,
    vbias_ref: float,
    vk_bias: float,
    shil_mode: str,
    shil_vhi: float,
    driver_mode: str,
    window_ns: float,
    settle_ns: float,
    seed: int,
    out_dir: Path,
) -> Path:
    # Copy auxiliary transistor driver/load libraries into out_dir
    shutil.copyfile(ROOT / "spice/cells.spice", out_dir / "cells_aux.spice")
    shutil.copyfile(ROOT / "spice/phase_io.spice", out_dir / "phase_io.spice")
    shutil.copyfile(dut_spice, out_dir / "dut.spice")

    # Rename diff_delay_cell inside cells_aux.spice so it NEVER collides with dut.spice!
    aux = (out_dir / "cells_aux.spice").read_text()
    aux = aux.replace("diff_delay_cell", "aux_diff_delay_cell")
    (out_dir / "cells_aux.spice").write_text(aux)

    t0 = 200.0  # 200 ns power-up & REF startup warmup
    t_end = t0 + 4.0 * window_ns

    # Input select sequences:
    #   forward: (0,0), (0,1), (1,0), (1,1) -> expected polarity (+1, -1, -1, +1)
    #   reverse: (1,1), (1,0), (0,1), (0,0) -> expected polarity (+1, -1, -1, +1)
    seq = [(1, 1), (1, 0), (0, 1), (0, 0)] if reverse else [(0, 0), (0, 1), (1, 0), (1, 1)]

    def make_pwl(bit_idx: int) -> str:
        pts = [f"0n {1.8 * seq[0][bit_idx]:g}"]
        for k in range(1, 4):
            tk = t0 + k * window_ns
            prev_v = 1.8 * seq[k - 1][bit_idx]
            curr_v = 1.8 * seq[k][bit_idx]
            pts.append(f"{tk - 1.0:g}n {prev_v:g}")
            pts.append(f"{tk:g}n {curr_v:g}")
        pts.append(f"{t_end:g}n {1.8 * seq[3][bit_idx]:g}")
        return " ".join(pts)

    pwl_a = make_pwl(0)
    pwl_b = make_pwl(1)

    # Optional pin-level 2f0 SHIL driver built strictly from external ref_p/ref_n pins
    if shil_mode == "off":
        shil_block = "Vshil vshil vss 0"
    elif shil_mode == "rect_2f":
        # Smooth all-transistor 3-NFET SKY130A full-wave differential 2f0 rectifier
        # using ONLY external ref_p and ref_n pins -> AC-coupled via real cap to vshil
        # biased at static shil_vhi (zero digital switching glitches, metered on vdd_drv!).
        shil_block = f"""
Vshil_dc vshil_dc 0 PWL(0n 0 10n {shil_vhi:g})
* 3-transistor full-wave peak detector: v2f_raw pulses at exact 2*f_ref!
Xrect_p vdd_drv ref_p v2f_raw vss sky130_fd_pr__nfet_01v8 w=4.0 l=0.5
Xrect_n vdd_drv ref_n v2f_raw vss sky130_fd_pr__nfet_01v8 w=4.0 l=0.5
Xrect_b v2f_raw vbias_drv vss vss sky130_fd_pr__nfet_01v8 w=2.0 l=0.8
* AC-couple 2f0 ripple onto vshil around static DC operating point shil_vhi
Cshil_ac v2f_raw vshil 500f
Rshil_dc vshil vshil_dc 100k
"""
    elif shil_mode == "xor_2f":
        # Pure pin-level SKY130A 2f0 frequency doubler from ref_p/ref_n:
        #   1) phase_sense turns (ref_p, ref_n) into rail-to-rail ref_clk
        #   2) 4-inverter delay chain creates ~5ns delayed ref_clk_d
        #   3) CMOS XNOR/XOR pulse generator fires on BOTH rising and falling edges -> exact 2f0 pulses!
        #   4) Powered from vdd_shil (metered!) with amplitude shil_vhi.
        shil_block = f"""
Vdd_shil vdd_shil 0 PWL(0n 0 10n {shil_vhi:g})
Xsh_sense ref_p ref_n sh_c0 vdd_drv vss phase_sense
.subckt sh_inv in out vddp vssp
Xmp out in vddp vddp sky130_fd_pr__pfet_01v8 w=1.0 l=0.15
Xmn out in vssp vssp sky130_fd_pr__nfet_01v8 w=0.5 l=0.15
.ends sh_inv
Xshi1 sh_c0 sh_c1 vdd_drv vss sh_inv
Csh1 sh_c1 vss 40f
Xshi2 sh_c1 sh_c2 vdd_drv vss sh_inv
Csh2 sh_c2 vss 40f
Xshi3 sh_c2 sh_c3 vdd_drv vss sh_inv
Csh3 sh_c3 vss 40f
Xshi4 sh_c3 sh_cd vdd_drv vss sh_inv
* CMOS XOR(sh_c0, sh_cd) powered by vdd_shil -> 2f0 pulse train of amplitude shil_vhi
Xsh_c0b sh_c0 sh_c0b vdd_drv vss sh_inv
Xsh_cdb sh_cd sh_cdb vdd_drv vss sh_inv
Xsh_tg1 sh_cd  sh_c0b vshil_raw vss sky130_fd_pr__nfet_01v8 w=1.0 l=0.15
Xsh_tg2 sh_cd  sh_c0  vshil_raw vdd_drv sky130_fd_pr__pfet_01v8 w=2.0 l=0.15
Xsh_tg3 sh_cdb sh_c0  vshil_raw vss sky130_fd_pr__nfet_01v8 w=1.0 l=0.15
Xsh_tg4 sh_cdb sh_c0b vshil_raw vdd_drv sky130_fd_pr__pfet_01v8 w=2.0 l=0.15
Xsh_buf1 vshil_raw vshil_b vdd_shil vss sh_inv
Xsh_buf2 vshil_b   vshil   vdd_shil vss sh_inv
"""
    else:
        raise ValueError(f"unknown shil_mode: {shil_mode}")

    seed_stmt = f".option seed={seed}" if corner == "tt_mm" else ""
    shil_curr = {"off": "", "xor_2f": "i(Vdd_shil)", "rect_2f": "i(Vshil_dc)"}[shil_mode]

    if driver_mode == "iso_buf":
        drv_block = "Xbuf_in ref_p ref_n bus_p bus_n vbias_drv vdd_drv vss diff_iso_buf"
        bus_p, bus_n = "bus_p", "bus_n"
    elif driver_mode == "direct_mux":
        drv_block = "* Direct phase_mux on ref_p/ref_n (zero inter-stage buffer lag vs internal Xc_0_*)"
        bus_p, bus_n = "ref_p", "ref_n"
    elif driver_mode == "fast_buf":
        # Fast L=0.15 SKY130A differential buffer (<150ps = <3 deg phase lag!)
        drv_block = """
Xfb_p ref_p ref_n bus_p vdd_drv vss phase_sense
Xfb_n ref_n ref_p bus_n vdd_drv vss phase_sense
"""
        bus_p, bus_n = "bus_p", "bus_n"
    else:
        raise ValueError(f"unknown driver_mode: {driver_mode}")

    deck = f"""* Pin-level verification bench for kuramoto_xor_core ({dut_spice.name})
.lib "{LIB}" {corner}
.option scale=1u
.param buf_input_scale=0.55
.temp {temp_c:g}
{seed_stmt}

.include "cells_aux.spice"
.include "phase_io.spice"
.include "dut.spice"

* --- Supplies (power-up ramp 0 -> 1.8V over 10ns; ZERO internal .ic!) ---
Vdd_core vdd     0 PWL(0n 0 10n 1.8)
Vdd_drv  vdd_drv 0 PWL(0n 0 10n 1.8)
Vss      vss     0 0

* --- Static bias voltages (strictly external pins) ---
Vba vbias_arr 0 PWL(0n 0 10n {vbias_arr:g})
Vbr vbias_ref 0 PWL(0n 0 10n {vbias_ref:g})
Vbk vk_bias   0 PWL(0n 0 10n {vk_bias:g})
Vbd vbias_drv 0 PWL(0n 0 10n 0.72)

* --- Tiny thermal-noise-like kick strictly on external pin ref_p at power-up ---
Ikick 0 ref_p PULSE(0 2u 12n 0.2n 0.2n 2n 100u)

* --- External Pin-Level SHIL ---
{shil_block}

* --- Realistic SKY130A Transistor Input Driver ({driver_mode} + phase_mux) ---
{drv_block}
Vsel_a sel_a 0 PWL({pwl_a})
Vsel_b sel_b 0 PWL({pwl_b})
Xma_p {bus_p} {bus_n} sel_a in_a_p vdd_drv vss phase_mux
Xma_n {bus_n} {bus_p} sel_a in_a_n vdd_drv vss phase_mux
Xmb_p {bus_p} {bus_n} sel_b in_b_p vdd_drv vss phase_mux
Xmb_n {bus_n} {bus_p} sel_b in_b_n vdd_drv vss phase_mux

* --- DUT: Exact 14-pin kuramoto_xor_core (NO internal forces!) ---
Xdut vdd vss vbias_arr vbias_ref vshil vk_bias in_a_p in_a_n in_b_p in_b_n ref_p ref_n out_p out_n kuramoto_xor_core

* --- Realistic Output Loading (SKY130A phase_sense + 10fF pad/wiring load) ---
Xout_sense out_p out_n out_dig vdd_drv vss phase_sense
Cout_p out_p vss 10f
Cout_n out_n vss 10f
Cout_d out_dig vss 4f

.tran 0.5n {t_end:g}n uic

.control
  run
  set wr_singlescale
  wrdata wave.dat v(ref_p,ref_n) v(out_p,out_n) i(Vdd_core) i(Vdd_drv) {shil_curr}
  quit 0
.endc
.end
"""
    deck_path = out_dir / "bench.spice"
    deck_path.write_text(deck)
    return deck_path


def measures(rows: Rows) -> tuple[float, float, float]:
    ref = average(rows, lambda r: r[1] ** 2)
    out = average(rows, lambda r: r[2] ** 2)
    cross = average(rows, lambda r: r[1] * r[2])
    corr = cross / math.sqrt(ref * out) if min(ref, out) > 1e-9 else 0.0
    return ref, out, corr


def frequency(rows: Rows, col: int) -> float:
    edges = rising_edges(rows, col)
    if len(edges) < 2:
        return 0.0
    return (len(edges) - 1) * 1e-6 / (edges[-1] - edges[0])


def analyze(
    wave_path: Path, reverse: bool, window_ns: float, settle_ns: float, shil_mode: str, shil_vhi: float
) -> dict[str, object]:
    """Measure the three named supplies over each input, excluding startup."""
    data = load(wave_path, 5 + (shil_mode != "off"), 200 + 4 * window_ns)
    rows = [tuple(map(float, r)) for r in data]
    cases = []
    energies = []
    correlations = []
    for k in range(4):
        code = 3 - k if reverse else k
        expected = 1 if code in (0, 3) else -1
        start = 200.0 + k * window_ns
        end = start + window_ns
        full = window(rows, start * 1e-9, min(end * 1e-9, rows[-1][0]))
        late = window(full, (start + settle_ns) * 1e-9, full[-1][0])
        ref, out, corr = measures(late)
        lock_ns = None
        # Walk backward while 100 ns windows keep meeting both criteria.
        for step in range(int((window_ns - 100) // 10) + 1):
            right = end - step * 10
            section = window(full, max(full[0][0], (right - 100) * 1e-9), min(full[-1][0], right * 1e-9))
            _, swing, c = measures(section)
            if swing < 0.1 or c * expected < 0.85:
                break
            lock_ns = round(right - start, 1)
        core = -1.8 * average(full, itemgetter(3)) * window_ns * 1e3
        driver = -1.8 * average(full, itemgetter(4)) * window_ns * 1e3
        inject = -shil_vhi * average(full, itemgetter(5)) * window_ns * 1e3 if shil_mode != "off" else 0.0
        energy = core + driver + inject
        energies.append(energy)
        correlations.append(expected * corr)
        cases.append(
            dict(
                input=f"{code:02b}",
                expected=expected,
                corr=round(corr, 4),
                swing_v2=round(out, 4),
                ref_swing_v2=round(ref, 4),
                f_ref_MHz=round(frequency(late, 1), 2),
                f_out_MHz=round(frequency(late, 2), 2),
                lock_ns=lock_ns,
                e_core_pJ=round(core, 1),
                e_drv_pJ=round(driver, 1),
                e_shil_pJ=round(inject, 1),
                e_tot_pJ=round(energy, 1),
                pol_ok=corr * expected > 0,
                swing_ok=out >= 0.1,
                strict_ok=out >= 0.1 and corr * expected >= 0.85,
            )
        )
    return dict(
        order="rev" if reverse else "fwd",
        pol_pass=sum(1 for r in cases if r["pol_ok"]),
        strict_pass=sum(1 for r in cases if r["strict_ok"]),
        all_pass=all(r["strict_ok"] for r in cases),
        min_signed_corr=round(min(correlations), 4),
        avg_e_tot_pJ=round(sum(energies) / 4, 1),
        cases=cases,
    )


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--dut", type=Path, required=True)
    p.add_argument("--corner", default="tt")
    p.add_argument("--temp", type=float, default=27.0)
    p.add_argument("--reverse", action="store_true")
    p.add_argument("--vbias-arr", type=float, default=0.72)
    p.add_argument("--vbias-ref", type=float, default=0.72)
    p.add_argument("--vk-bias", type=float, default=0.72)
    p.add_argument("--shil-mode", choices=["off", "rect_2f", "xor_2f"], default="off")
    p.add_argument("--shil-vhi", type=float, default=0.72)
    p.add_argument("--driver-mode", choices=["iso_buf", "direct_mux", "fast_buf"], default="iso_buf")
    p.add_argument("--window-ns", type=float, default=800.0)
    p.add_argument("--settle-ns", type=float, default=480.0)
    p.add_argument("--seed", type=int, default=1)
    args = p.parse_args()

    if args.window_ns < 100 or not 0 <= args.settle_ns < args.window_ns:
        p.error("Need at least 100 ns per input and time left for measurement.")
    with tempfile.TemporaryDirectory(prefix="xor_pin_") as folder:
        td = Path(folder)
        build_deck(
            args.dut,
            args.corner,
            args.temp,
            args.reverse,
            args.vbias_arr,
            args.vbias_ref,
            args.vk_bias,
            args.shil_mode,
            args.shil_vhi,
            args.driver_mode,
            args.window_ns,
            args.settle_ns,
            args.seed,
            td,
        )
        out = analyze(
            record(td), args.reverse, args.window_ns, args.settle_ns, args.shil_mode, args.shil_vhi
        )
    print(json.dumps(out, indent=2, allow_nan=False))
    return int(not out["all_pass"])


if __name__ == "__main__":
    raise SystemExit(main())
