"""Measure B's signed phase lead over A on a physically reciprocal quadrature edge."""

import argparse
import bisect
import cmath
import csv
import math
import shutil
import tempfile
from pathlib import Path

from run_sky130 import (
    INIT,
    PDK,
    SPICE,
    average,
    execute,
    rising_edges,
    waveform,
    window,
)


def phase_leads(a: list[float], b: list[float], start: float) -> list[float]:
    """Angle of each rising B edge within the surrounding A period."""
    angles = []
    for edge in b:
        if max(a[0], start) <= edge < a[-1]:
            j = bisect.bisect_right(a, edge)
            left, right = a[j - 1], a[j]
            angles.append((180 - 360 * (edge - left) / (right - left)) % 360 - 180)
    if not angles:
        raise ValueError("No overlapping periods")
    return angles


def frequency(edges: list[float]) -> float:
    if len(edges) < 3:
        raise ValueError("Need at least two cycles")
    return (len(edges) - 1) / (edges[-1] - edges[0]) * 1e-6


def run_trial(
    out: Path, lib: Path, sign: int, scale: float, temp: float, seed: int, enabled: bool
) -> dict[str, float]:
    directory = Path(tempfile.mkdtemp(prefix="jk-", dir=out))
    shutil.copy(SPICE / "cells.spice", directory)
    section = "tt_mm" if seed else "tt"
    (directory / "models.spice").write_text(
        f'.lib "{lib}" {section}\n.option scale=1u seed={seed or 1}\n'
        f".param buf_input_scale=.55 size_b={scale} drive={0.74 if enabled else 0}\n.temp {temp}\n"
    )
    (directory / ".spiceinit").write_text(INIT)
    deck = (SPICE / "tb_jk_pair.spice").read_text()
    if sign == 1:
        aq, bq = "aqn aqp", "bqp bqn"
    else:
        aq, bq = "aqp aqn", "bqn bqp"
    (directory / "bench.spice").write_text(deck.replace("@AQ@", aq).replace("@BQ@", bq))
    rows = waveform(directory, execute(directory))
    ea, eb = (rising_edges(rows, col) for col in (1, 2))

    def freq(edges: list[float], start: float, end: float) -> float:
        return frequency([v for v in edges if start <= v <= end])

    fa, fb = (freq(e, 1.35e-6, 2e-6) for e in (ea, eb))
    phase = phase_leads(ea, eb, 1.35e-6)
    final = window(rows, 1.35e-6, 2e-6)

    def peak_to_peak(col: int) -> float:
        values = [r[col] for r in final]
        return max(values) - min(values)

    swing = min(peak_to_peak(1), peak_to_peak(2))
    worst = max(abs((v - sign * 90 + 180) % 360 - 180) for v in phase)
    return {
        "sign": sign,
        "enabled": enabled,
        "scale_b": scale,
        "temp_C": temp,
        "seed": seed,
        "uncoupled_A_MHz": freq(ea, 100e-9, 400e-9),
        "uncoupled_B_MHz": freq(eb, 100e-9, 400e-9),
        "final_A_MHz": fa,
        "final_B_MHz": fb,
        "phase_deg": math.degrees(cmath.phase(sum(cmath.rect(1, math.radians(v)) for v in phase))),
        "worst_error_deg": worst,
        "checked_edges": len(phase),
        "min_Vpp": swing,
        "full_pJ": average(rows, lambda r: -1.8 * r[3]) * (rows[-1][0] - rows[0][0]) * 1e12,
        "qualified": bool(worst <= 15 and abs(fb / fa - 1) <= 0.01 and swing >= 0.6),
    }


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--pdk-root", type=Path, default=PDK)
    p.add_argument("--temp", type=float, default=27)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--scale", type=float, nargs="+", default=[1.0, 1.05])
    p.add_argument("--off-control", action="store_true")
    args = p.parse_args()
    if (
        args.seed < 0
        or not math.isfinite(args.temp)
        or any(not math.isfinite(x) or x <= 0 for x in args.scale)
    ):
        p.error("invalid seed, temperature, or transistor scale")
    lib = (args.pdk_root.expanduser() / "sky130A/libs.tech/ngspice/sky130.lib.spice").resolve(strict=True)
    args.out.mkdir(parents=True, exist_ok=True)
    dest = Path(tempfile.mkdtemp(prefix="pair-matrix-", dir=args.out)).resolve()
    print(dest, flush=True)
    passed = True
    with (dest / "results.csv").open("w") as out:
        writer = None
        for scale in args.scale:
            for sign, enabled in [(1, True), (-1, True)] + ([(1, False)] if args.off_control else []):
                row = run_trial(dest, lib, sign, scale, args.temp, args.seed, enabled)
                if writer is None:
                    writer = csv.DictWriter(out, fieldnames=row)
                    writer.writeheader()
                writer.writerow(row)
                out.flush()
                print(
                    sign,
                    scale,
                    enabled,
                    round(row["phase_deg"], 2),
                    row["qualified"],
                    flush=True,
                )
                passed &= bool(row["qualified"]) or not enabled
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
