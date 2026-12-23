"""
Run single-die sequential 4-input SKY130A XOR characterization:
  - Nominal control (forward 00->01->10->11 AND reverse 11->10->01->00 memorylessness check)
  - Seeded local Monte Carlo mismatch trials (tt_mm, e.g., seeds 1..10)
Distinguishes Swing (>= 0.10 V^2), Sign (correct polarity), and Strict Correlation (|corr| >= 0.85).
"""

from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import TypedDict

from run_sky130 import INIT, PDK, SPICE


class Trial(TypedDict):
    tag: str
    section: str
    seed: int | None
    reverse: bool
    rc: int
    errors: bool
    passed_strict: bool
    scalars: dict[str, float]
    log: str


def parse_scalars(log_text: str) -> dict[str, float]:
    vals: dict[str, float] = {}
    for line in log_text.splitlines():
        m = re.match(r"^\s*([a-zA-Z0-9_]+)\s*=\s*([+-]?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)\s*$", line)
        if m:
            vals[m.group(1).lower()] = float(m.group(2))
    return vals


def run_one(
    library: Path,
    out_dir: Path,
    corner: str,
    temp: float,
    seed: int | None,
    reverse_order: bool = False,
    use_shil: int = 1,
    shil_offset: float = 0.0,
    buf_input_scale: float = 0.55,
) -> Trial:
    section = corner + ("_mm" if seed is not None else "")
    tag = f"seed{seed}" if seed is not None else ("nom_rev" if reverse_order else "nom_fwd")
    run_dir = Path(tempfile.mkdtemp(prefix=f"samedie-{section}-{temp:g}C-{tag}-", dir=out_dir)).resolve()

    deck = (SPICE / "tb_xor_samedie.spice").read_text()
    seed_opt = f" seed={seed} seedinfo" if seed is not None else ""
    model_setup = (
        f'.lib "{library}" {section}\n'
        f".option scale=1u{seed_opt}\n"
        f".param buf_input_scale={buf_input_scale}\n"
        f".temp {temp}"
    )
    deck = deck.replace('.include "models_bsim3.spice"', model_setup)
    deck = deck.replace(".param use_shil=1", f".param use_shil={use_shil}")
    deck = deck.replace(".param shil_offset=0.0", f".param shil_offset={shil_offset:g}")
    if reverse_order:
        deck = deck.replace(".param reverse_order=0", ".param reverse_order=1")

    shutil.copyfile(SPICE / "cells.spice", run_dir / "cells.spice")
    (run_dir / "bench.spice").write_text(deck)
    (run_dir / ".spiceinit").write_text(INIT)

    log_path = run_dir / "ngspice.log"
    with log_path.open("w") as f:
        res = subprocess.run(
            ["ngspice", "-b", "bench.spice"],
            cwd=run_dir,
            stdout=f,
            stderr=subprocess.STDOUT,
        )

    report = log_path.read_text(errors="replace")
    errors = bool(re.search(r"(?im)^\s*(?:fatal|error)[: ]|simulation\(s\) aborted", report))
    scalars = parse_scalars(report)
    passed_strict = (
        res.returncode == 0 and not errors and bool(re.search(r"(?m)^OVERALL RESULT: 4/4 PASS", report))
    )
    return {
        "tag": tag,
        "section": section,
        "seed": seed,
        "reverse": reverse_order,
        "rc": res.returncode,
        "errors": errors,
        "passed_strict": passed_strict,
        "scalars": scalars,
        "log": str(log_path),
    }


def fmt_row(r: Trial) -> str:
    sc: dict[str, float] = r["scalars"]
    err_flag = bool(r["errors"])
    has_corrs = all(f"corr_{k}" in sc for k in range(4))
    has_swings = all(f"m{k}" in sc for k in range(4))
    if not has_corrs or not has_swings:
        kind = "SIM_ERROR" if err_flag else "INCOMPLETE"
        return f"{str(r['tag']):>8} | {kind} (rc={r['rc']}, missing scalars) log={r['log']}"

    c = [sc[f"corr_{k}"] for k in range(4)]
    m = [sc[f"m{k}"] for k in range(4)]
    sw_p = int(round(sc["swing_pass"])) if "swing_pass" in sc else sum(1 for v in m if v >= 0.10)
    exp_s = (1.0, -1.0, -1.0, 1.0)
    sg_p = (
        int(round(sc["sign_pass"]))
        if "sign_pass" in sc
        else sum(1 for v, s in zip(c, exp_s, strict=True) if v * s > 0)
    )
    cp_p = (
        int(round(sc["corr_pass"]))
        if "corr_pass" in sc
        else sum(1 for v, mv, s in zip(c, m, exp_s, strict=True) if mv >= 0.10 and v * s >= 0.85)
    )

    f_pairs = [
        (sc[f"f_ref_{k}"], sc[f"f_out_{k}"]) for k in range(4) if f"f_ref_{k}" in sc and f"f_out_{k}" in sc
    ]
    if f_pairs:
        fref_str = f"{f_pairs[0][0]:5.2f}"
        max_df_pct = max(abs(fo - fr) / max(1e-6, fr) * 100.0 for fr, fo in f_pairs)
        df_str = f"{max_df_pct:4.2f}%"
        if len(f_pairs) < 4:
            df_str = f"{df_str}*"
    else:
        fref_str = "  N/A"
        df_str = "  N/A"

    p_vals = [sc[f"p{k}_uw"] for k in range(4) if f"p{k}_uw" in sc]
    p_str = f"{sum(p_vals) / len(p_vals):5.1f}uW" if p_vals else "   N/A "
    min_m = min(m)

    if err_flag:
        status = "SIM_ERROR"
    elif r["passed_strict"]:
        status = "PASS"
    elif sg_p == 4 and sw_p == 4:
        status = "SIGN_OK"
    else:
        status = "FAIL"

    return (
        f"{str(r['tag']):>8} | {c[0]:+6.3f} {c[1]:+6.3f} {c[2]:+6.3f} {c[3]:+6.3f} | "
        f"sw={sw_p}/4 sg={sg_p}/4 st={cp_p}/4 | minM={min_m:4.2f} | "
        f"fRef={fref_str} max|df|={df_str:>6} | P={p_str} | {status}"
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pdk-root", type=Path, default=PDK)
    parser.add_argument("--corner", choices=("tt", "ff", "ss", "sf", "fs"), default="tt")
    parser.add_argument("--temp", type=float, default=27.0)
    parser.add_argument("--mc", type=int, default=10, help="number of sequential mismatch seeds")
    parser.add_argument("--seed", type=int, default=1, help="starting mismatch seed")
    parser.add_argument("--use-shil", type=int, choices=(0, 1), default=1)
    parser.add_argument(
        "--shil-offset",
        type=float,
        default=0.0,
        help="Volts subtracted from array vbias during SHIL (ramped with shil_env, gated by use_shil; e.g. 0.02 = -20 mV)",
    )
    parser.add_argument("--skip-nominal", action="store_true")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    if args.seed < 1 or args.mc < 0 or (args.skip_nominal and args.mc == 0):
        parser.error("use a positive seed and select at least one nominal or mismatch trial")
    library = args.pdk_root.expanduser().resolve() / "sky130A/libs.tech/ngspice/sky130.lib.spice"
    if not library.is_file():
        parser.error(f"missing SKY130A model library at {library}")
    args.out.mkdir(parents=True, exist_ok=True)

    print("=" * 118, flush=True)
    print(
        f"SKY130A SINGLE-DIE SEQUENTIAL 4-INPUT XOR BENCH  "
        f"(corner={args.corner}, temp={args.temp:g}C, use_shil={args.use_shil}, "
        f"shil_offset={args.shil_offset:g}V, freq_scale=1.00)",
        flush=True,
    )
    print(
        "  Expected signs (fwd 00,01,10,11 and rev 11,10,01,00): +, -, -, +  |  Strict: minM>=0.10 & |corr|>=0.85",
        flush=True,
    )
    print("=" * 118, flush=True)
    print(
        f"{'Trial':>8} | {'w0':>6} {'w1':>6} {'w2':>6} {'w3':>6} | "
        f"{'Swing  Sign   Strict':^20} | {'minM':>9} | {'fRef   max|df|':^22} | {'Power':>9} | Status",
        flush=True,
    )
    print("-" * 118, flush=True)

    all_trials: list[Trial] = []
    if not args.skip_nominal:
        r_fwd = run_one(
            library,
            args.out,
            args.corner,
            args.temp,
            seed=None,
            reverse_order=False,
            use_shil=args.use_shil,
            shil_offset=args.shil_offset,
        )
        all_trials.append(r_fwd)
        print(fmt_row(r_fwd), flush=True)
        r_rev = run_one(
            library,
            args.out,
            args.corner,
            args.temp,
            seed=None,
            reverse_order=True,
            use_shil=args.use_shil,
            shil_offset=args.shil_offset,
        )
        all_trials.append(r_rev)
        print(fmt_row(r_rev), flush=True)
        print("-" * 118, flush=True)

    mc_results: list[Trial] = []
    for sd in range(args.seed, args.seed + args.mc):
        r = run_one(
            library,
            args.out,
            args.corner,
            args.temp,
            seed=sd,
            reverse_order=False,
            use_shil=args.use_shil,
            shil_offset=args.shil_offset,
        )
        mc_results.append(r)
        all_trials.append(r)
        print(fmt_row(r), flush=True)

    mandatory_keys = [f"{p}{k}" for k in range(4) for p in ("corr_", "m", "f_ref_", "f_out_")] + [
        f"p{k}_uw" for k in range(4)
    ]

    if mc_results:
        n_mc = len(mc_results)
        n_err = sum(1 for r in mc_results if r["errors"])
        valid = [
            r for r in mc_results if not r["errors"] and all(f"corr_{k}" in r["scalars"] for k in range(4))
        ]
        n_sw = sum(1 for r in valid if int(round(r["scalars"].get("swing_pass", 0))) == 4)
        n_sg = sum(1 for r in valid if int(round(r["scalars"].get("sign_pass", 0))) == 4)
        n_st = sum(1 for r in valid if r["passed_strict"])
        case_sg = sum(int(round(r["scalars"].get("sign_pass", 0))) for r in valid)
        case_st = sum(int(round(r["scalars"].get("corr_pass", 0))) for r in valid)
        print("=" * 118, flush=True)
        print(
            f"SAME-DIE MISMATCH SUMMARY ({n_mc} dies, sim_errors={n_err}, {4 * n_mc} total cases): "
            f"Swing 4/4 = {n_sw}/{n_mc} | Sign 4/4 = {n_sg}/{n_mc} ({case_sg}/{4 * n_mc} cases) | "
            f"Strict(|corr|>=0.85) 4/4 = {n_st}/{n_mc} ({case_st}/{4 * n_mc} cases)",
            flush=True,
        )
        print("=" * 118, flush=True)

    # Exit status after printing all trials:
    #   2 = simulator error or missing mandatory scalar measurements
    #   1 = valid simulation(s) missed strict 4/4 threshold
    #   0 = all trials clean and strict 4/4 PASS
    has_sim_or_missing = any(
        bool(r["errors"]) or not all(k in r["scalars"] for k in mandatory_keys) for r in all_trials
    )
    if has_sim_or_missing:
        return 2
    if any(not bool(r["passed_strict"]) for r in all_trials):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
