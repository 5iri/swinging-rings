"""Characterize a single physical three-input frozen ternary oscillator neuron."""

import argparse
import csv
import itertools
import json
import math
import shutil
import sys
import tempfile
from bisect import bisect_left
from operator import itemgetter
from pathlib import Path

from run_sky130 import (
    INIT,
    PDK,
    SPICE,
    Row,
    Rows,
    average,
    execute,
    rising_edges,
    waveform,
    window,
)
from run_tile4x4 import alignment, frequency, variance

Result = dict[str, float | None]


APPLY = 653e-9
STOP = 2.053e-6


def vote_deck(vote: int) -> str:
    sign = 1 if vote > 0 else -1
    products = [
        sign,
        sign,
        sign if abs(vote) == 3 else (-sign if abs(vote) == 1 else 0),
    ]
    lines = ["Xenable 0 vb apply vk vdd 0 phase_mux"]
    for i, (product, base_weight) in enumerate(zip(products, (1, -1, 1), strict=True)):
        weight = base_weight if product else 0
        flip = "vdd" if product * weight < 0 else "0"
        pos = "vdd" if weight > 0 else "0"
        neg = "vdd" if weight < 0 else "0"
        lines.extend(
            [
                f"Xinp{i} rp rn {flip} ip{i} vdd 0 phase_mux",
                f"Xinn{i} rn rp {flip} in{i} vdd 0 phase_mux",
                f"Xpos{i} 0 vk {pos} kp{i} vdd 0 phase_mux",
                f"Xneg{i} 0 vk {neg} kn{i} vdd 0 phase_mux",
                f"Xp{i} ip{i} in{i} op on kp{i} vdd 0 coupler_plus_1way",
                f"Xn{i} ip{i} in{i} op on kn{i} vdd 0 coupler_minus_1way",
            ]
        )
    return "\n".join(lines) + "\n"


def sample(rows: Rows, t: float, times: list[float]) -> Row:
    idx = bisect_left(times, t)
    if rows[idx][0] == t:
        return rows[idx]
    a, b = rows[idx - 1 : idx + 1]
    f = (t - a[0]) / (b[0] - a[0])
    return tuple(x + f * (y - x) for x, y in zip(a, b, strict=True))


def score(rows: Rows, vote: int, scale: float, seed: int) -> Result:
    if not rows or len(rows[0]) != 6:
        raise ValueError("invalid transient")
    free = window(rows, 150e-9, 450e-9)
    final = window(rows, STOP - 300e-9, STOP)
    fref, fout = frequency(free, 2), frequency(free, 3)
    if not (fref and fout):
        raise ValueError("missing oscillator crossings before reset")
    edges = rising_edges(rows, 4, 0.9)
    edges = [t for t in edges if APPLY <= t and t + 3e-9 <= STOP]
    if len(edges) < 5 or edges[-1] < STOP - 2e-6 / fref:
        raise ValueError("missing final reference clock")
    times = [r[0] for r in rows]
    sampled = [sample(rows, t + 3e-9, times)[5] for t in edges]
    correct = [v >= 1.44 if vote > 0 else v <= 0.36 for v in sampled]
    first = max((i + 1 for i, ok in enumerate(correct) if not ok), default=0)
    ref_swing = variance(final, 2)
    out_swing = variance(final, 3)
    fref_final, fout_final = frequency(final, 2), frequency(final, 3)
    active = bool(fref_final and fout_final and min(ref_swing, out_swing) >= 0.10)
    accepted = active and len(edges) - first >= 4
    seen = edges[first] + 3e-9 if accepted else None
    verified = edges[first + 3] + 3e-9 if accepted else None
    late = [ok for ok, t in zip(correct, edges, strict=True) if t >= STOP - 300e-9]

    def energy(start: float, end: float) -> float:
        return average(window(rows, start, end), lambda r: r[1]) * (end - start) * 1e12

    return {
        "vote": vote,
        "scale": scale,
        "seed": seed,
        "free_ref_MHz": fref,
        "free_out_MHz": fout,
        "detuning_pct": (fout / fref - 1) * 100,
        "final_ref_MHz": fref_final,
        "final_out_MHz": fout_final,
        "ref_swing_V2": ref_swing,
        "out_swing_V2": out_swing,
        "final_correlation": alignment(final, 0),
        "ref_V_at_clock": sum(sample(rows, t, times)[2] for t in edges if t >= STOP - 300e-9) / len(late),
        "last_errors": late.count(False),
        "last_samples": len(late),
        "accepted": accepted,
        "settle_ns": (seen - APPLY) * 1e9 if seen is not None else None,
        "confirmed_ns": (verified - APPLY) * 1e9 if verified is not None else None,
        "confirmed_pJ": energy(rows[0][0], verified) if verified is not None else None,
        "full_attempt_pJ": energy(rows[0][0], STOP),
        "post_apply_pJ": energy(APPLY, STOP),
        "calibration_pJ": energy(rows[0][0], 450e-9),
        "calibration_uW": average(free, lambda row: row[1]) * 1e6,
        "write_release_pJ": energy(450e-9, APPLY),
    }


def probe_deck(deck: str) -> str:
    """Place zero-volt ammeters only on reference, SHIL, and readout rails."""
    groups = {
        "Xref": "ref",
        "Xri": "ref",
        "Xrq": "ref",
        "Xbias": "bias",
        "Xclk": "read",
        "Xread": "read",
    }
    lines = []
    for line in deck.splitlines():
        tokens = line.split()
        if tokens and tokens[0] in groups:
            tokens[-3] = "v_" + groups[tokens[0]]
            line = " ".join(tokens)
        lines.append(line)
        if line.startswith("Vrail "):
            lines.extend(f"Vprobe_{g} vdd v_{g} 0" for g in ("ref", "bias", "read"))
        if line.startswith("wrdata wave.txt"):
            lines.append("wrdata rails.txt i(Vprobe_ref) i(Vprobe_bias) i(Vprobe_read)")
    return "\n".join(lines) + "\n"


def rail_energy(folder: Path, result: Result) -> None:
    rows = [tuple(map(float, line.split())) for line in (folder / "rails.txt").read_text().splitlines()]
    confirmed = result["confirmed_ns"]
    end = APPLY + confirmed * 1e-9 if confirmed is not None else STOP
    active = window(rows, rows[0][0], end)
    for col, name in enumerate(("reference_buffers", "bias_shil", "clock_readout"), start=1):
        result[name + "_pJ"] = 1.8 * average(active, itemgetter(col)) * (end - rows[0][0]) * 1e12
    result["rail_integration_end_ns"] = end * 1e9


def run(args: argparse.Namespace, vote: int, scale: float, seed: int) -> Result:
    folder = Path(tempfile.mkdtemp(prefix=f"vote{vote:+d}-s{scale:g}-mm{seed}-", dir=args.out))
    lib = (args.pdk_root.expanduser() / "sky130A/libs.tech/ngspice/sky130.lib.spice").resolve(strict=True)
    (folder / "models.spice").write_text(
        f'.lib "{lib}" {"tt_mm" if seed else "tt"}\n.option scale=1u seed={seed or 1}\n.temp 27\n'
    )
    for name in ("cells.spice", "phase_io.spice", "physical_shil.spice"):
        shutil.copyfile(SPICE / name, folder / name)
    (folder / "votes.spice").write_text(vote_deck(vote))
    deck = (SPICE / "frozen_neuron.spice").read_text().replace("@SCALE@", str(scale))
    (folder / "bench.spice").write_text(probe_deck(deck) if args.energy_breakdown else deck)
    (folder / ".spiceinit").write_text(INIT)
    try:
        result = score(waveform(folder, execute(folder)), vote, scale, seed)
        if args.energy_breakdown:
            rail_energy(folder, result)
    except (OSError, ValueError) as exc:
        raise RuntimeError(f"Invalid simulation in {folder}: {exc}") from exc
    (folder / "result.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    return result


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--votes",
        type=int,
        nargs="+",
        choices=[-3, -2, -1, 1, 2, 3],
        default=[-3, -2, -1, 1, 2, 3],
    )
    p.add_argument("--scales", type=float, nargs="+", default=[0.8, 1, 1.15, 1.4])
    p.add_argument(
        "--seeds",
        type=int,
        nargs="+",
        default=[0],
        help="0 uses TT; positive seeds use tt_mm",
    )
    p.add_argument(
        "--energy-breakdown",
        action="store_true",
        help="instrument reference, SHIL and readout VDD branches",
    )
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--pdk-root", type=Path, default=PDK)
    args = p.parse_args()
    if any(s <= 0 or not math.isfinite(s) for s in args.scales) or any(i < 0 for i in args.seeds):
        p.error("scales must be finite and positive; seeds must be nonnegative")
    args.out.mkdir(parents=True, exist_ok=True)
    rows = []
    for vote, scale, seed in itertools.product(args.votes, args.scales, args.seeds):
        try:
            rows.append(run(args, vote, scale, seed))
        except (OSError, RuntimeError) as exc:
            print(exc, file=sys.stderr)
            return 2
        print(json.dumps(rows[-1], allow_nan=False), flush=True)
    with tempfile.NamedTemporaryFile(
        mode="w", prefix="trials-", suffix=".csv", dir=args.out, delete=False
    ) as fp:
        writer = csv.DictWriter(fp, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)
    print(fp.name)
    return 0 if all(r["accepted"] for r in rows) else 1


if __name__ == "__main__":
    raise SystemExit(main())
