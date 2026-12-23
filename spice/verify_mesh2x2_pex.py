#!/usr/bin/env python3
"""Compare the same 2 × 2 mesh with schematic, hierarchical and flat parasitics."""

import argparse
import json
import math
import shutil
import tempfile
from itertools import combinations
from pathlib import Path
from typing import TypedDict

import numpy as np
from layout_wave import LIB, load, record, uniform
from layout_wave import fft_freq as fft_freq

OUT = Path(__file__).resolve().parent
ROOT = OUT.parent
SCHEM = ROOT / "layout/ref_mesh2x2_lvs.spice"
HIER = ROOT / "layout/mesh2x2_local_pex.spice"
FLAT = ROOT / "layout/mesh2x2_flat_pex.spice"

DUTS = {
    "schem": (SCHEM, "mesh2x2_local", "ref"),
    "hier": (HIER, "mesh2x2_local", "hier"),
    "flat": (FLAT, "mesh2x2_flat", "flat"),
}

# probe map: ring -> (I+, I-, Q+, Q-) hierarchical suffixes (without xdut.)
PROBES = {
    "ref": {
        "X00": ("n00_p", "n00_n", "n00_qp", "n00_qn"),
        "X10": ("n10_p", "n10_n", "n10_qp", "n10_qn"),
        "X01": ("n01_p", "n01_n", "n01_qp", "n01_qn"),
        "X11": ("n11_p", "n11_n", "n11_qp", "n11_qn"),
    },
    "hier": {
        "X00": ("X00/ip", "X00/in", "X00/qp", "X00/qn"),
        "X10": ("X10/ip", "X10/in", "X10/qp", "X10/qn"),
        "X01": ("X01/ip", "X01/in", "X01/qp", "X01/qn"),
        "X11": ("X11/ip", "X11/in", "X11/qp", "X11/qn"),
    },
    "flat": {
        "X00": ("E3.ip_b", "E3.in_b", "X00.qp", "X00.qn"),
        "X10": ("E5.ip_a", "E5.in_a", "X10.qp", "X10.qn"),
        "X01": ("E3.ip_a", "E3.in_a", "X01.qp", "X01.qn"),
        "X11": ("E2.ip_a", "E2.in_a", "X11.qp", "X11.qn"),
    },
}
RINGS = ["X00", "X10", "X01", "X11"]
KICKNODE = {"ref": "xDUT.n00_p", "hier": "xDUT.X00/ip", "flat": "xDUT.E3.ip_b"}

CORNERS = [
    # id, corner, temp, vk, shil?
    ("TT27_uncoupled", "tt", 27.0, 0.0, False),
    ("TT27_coupled", "tt", 27.0, 0.72, False),
    ("TT27_coupled_SHIL", "tt", 27.0, 0.72, True),
    ("TTm40_coupled", "tt", -40.0, 0.72, False),
    ("TT85_coupled", "tt", 85.0, 0.72, False),
    ("FF27_coupled", "ff", 27.0, 0.72, False),
    ("SS27_coupled", "ss", 27.0, 0.72, False),
]

T_END_NS = 1000.0
STEP_NS = 0.5
MEAS_START_NS = 600.0  # last 400ns window


def build_deck(
    dut_path: Path,
    top: str,
    kind: str,
    corner: str,
    temp: float,
    vk: float,
    shil: bool,
    f_shil_mhz: float | None,
    outdir: Path,
) -> None:
    shutil.copyfile(dut_path, outdir / "dut.spice")
    probes = PROBES[kind]
    save_terms = []
    for r in RINGS:
        ip, inn, qp, qn = probes[r]
        save_terms.append(f"v(xdut.{ip},xdut.{inn})")
        save_terms.append(f"v(xdut.{qp},xdut.{qn})")
    save_terms.append("i(Vdd)")
    if shil:
        if f_shil_mhz is None or f_shil_mhz <= 0:
            raise ValueError("missing free-running frequency")
        # behavioral 2f0 SHIL: B-source sine with 5ns ramp envelope
        shil_block = (
            f"Bshil vshil 0 V=0.35+0.35*sin(2*3.14159265*{f_shil_mhz:.4f}e6*time)*min(1.0,time/5n)\n"
            f"Rshil vshil 0 1e9"
        )
    else:
        shil_block = "Vshil vshil 0 0"
    kick = KICKNODE[kind]
    deck = f"""* mesh2x2 pin-level signoff {kind} {corner} {temp}C vk={vk} shil={shil}
.lib "{LIB}" {corner}
.option scale=1u
.temp {temp:g}
.include "dut.spice"
Vdd vdd 0 PWL(0n 0 5n 1.8)
Vss vss 0 0
Vbias vbias 0 PWL(0n 0 5n 0.72)
Vk vk 0 PWL(0n 0 5n {vk:g})
{shil_block}
Ikick 0 {kick} PULSE(0 2u 6n 0.5n 0.5n 4n 100u)
Xdut vdd vss vbias vshil vk {top}
.tran {STEP_NS:g}n {T_END_NS:g}n uic
.control
run
set wr_singlescale
wrdata wave.dat {" ".join(save_terms)}
quit 0
.endc
.end
"""
    (outdir / "bench.spice").write_text(deck)


class Metrics(TypedDict):
    rings: dict[str, dict[str, float | None]]
    pairs: dict[str, dict[str, float]]
    P_avg_uW: float


def wrap(angle: float) -> float:
    return (angle + 180) % 360 - 180


def analyze(wave_path: Path) -> Metrics:
    data = load(wave_path, 10, T_END_NS)
    sample = uniform(data, MEAS_START_NS, T_END_NS)
    t = sample[:, 0]
    phases = {}
    rings: dict[str, dict[str, float | None]] = {}
    for i, name in enumerate(RINGS):
        col = 1 + 2 * i
        vi, vq = sample[:, col], sample[:, col + 1]
        fi, pi = fft_freq(t, vi)
        fq, pq = fft_freq(t, vq)
        phases[name] = (fi, pi, vi - vi.mean())
        diff = wrap(math.degrees(pq - pi))
        cold = data[(data[:, 0] > 5e-9) & (np.abs(data[:, col]) > 0.4), 0]
        rings[name] = dict(
            f_I_MHz=round(fi / 1e6, 3),
            f_Q_MHz=round(fq / 1e6, 3),
            Vpp_I=round(float(np.ptp(vi)), 4),
            Vpp_Q=round(float(np.ptp(vq)), 4),
            V2_I=round(float(np.mean(vi**2)), 5),
            V2_Q=round(float(np.mean(vq**2)), 5),
            IQerr_deg=round(abs(abs(diff) - 90), 2),
            dphi_deg=round(diff, 2),
            cold_ns=round(float(cold[0]) * 1e9, 1) if len(cold) else None,
        )
    pairs = {}
    for a, b in combinations(RINGS, 2):
        fa, pa, va = phases[a]
        fb, pb, vb = phases[b]
        denom = math.sqrt(float((va @ va) * (vb @ vb)))
        corr = float(va @ vb) / denom if denom else 0.0
        df = abs(fa - fb) / max(fa, 1e-9) * 100
        pairs[f"{a}-{b}"] = dict(
            corr=round(corr, 4),
            df_pct=round(df, 3),
            phase_deg=round(wrap(math.degrees(pb - pa)), 2),
            locked=fa > 0 and df < 2 and abs(corr) > 0.8,
        )
    return dict(rings=rings, pairs=pairs, P_avg_uW=round(-float(sample[:, 9].mean()) * 1.8e6, 2))


def run_one(
    kind: str, cid: str, corner: str, temp: float, vk: float, shil: bool, f_shil: float | None = None
) -> Metrics:
    dut, top, probes = DUTS[kind]
    with tempfile.TemporaryDirectory(prefix=f"m2x2_{kind}_{cid}_") as folder:
        build_deck(dut, top, probes, corner, temp, vk, shil, f_shil, Path(folder))
        return analyze(record(Path(folder)))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", type=Path, default=OUT / "mesh2x2_pex_results.json")
    ap.add_argument("--only", nargs="+", choices=list(DUTS), default=list(DUTS))
    args = ap.parse_args()
    results = []
    drive: dict[str, float] = {}
    for cid, corner, temp, vk, shil in sorted(CORNERS, key=lambda case: case[4]):
        for kind in args.only:
            f = drive.get(kind) if shil else None
            row: dict[str, object] = dict(
                kind=kind, case=cid, corner=corner, temp=temp, vk=vk, shil=shil, shil_f_MHz=f
            )
            try:
                m = run_one(kind, cid, corner, temp, vk, shil, f)
                row.update(m)
                row["ok"] = True
                if cid == "TT27_coupled":
                    freqs = [r["f_I_MHz"] for r in m["rings"].values()]
                    if all(freqs):
                        drive[kind] = 2 * sum(x for x in freqs if x is not None) / len(RINGS)
            except (OSError, RuntimeError, ValueError) as exc:
                row.update(ok=False, err=str(exc))
            print(kind, cid, row.get("P_avg_uW", row.get("err")), flush=True)
            results.append(row)
    args.out.write_text(json.dumps(results, indent=2, allow_nan=False) + "\n")
    return 0 if all(row["ok"] for row in results) else 2


if __name__ == "__main__":
    raise SystemExit(main())
