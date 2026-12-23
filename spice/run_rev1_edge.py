"""Program 00, 01, 10 and 11 into the same transistor edge during one transient."""

import argparse
import csv
import math
import tempfile
from pathlib import Path

from run_jk_pair import frequency, phase_leads
from run_sky130 import PDK, rising_edges, simulate, window

CODES = (0, 1, 2, 3, 1)


def pwl(name: str, initial: float, transitions: list[tuple[int, float]]) -> str:
    points = [f"0 {initial}"]
    value = initial
    for ns, level in sorted(transitions):
        points.extend((f"{ns}n {value}", f"{ns + 1}n {level}"))
        value = level
    return f"V{name} {name} 0 PWL({' '.join(points)})"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pdk-root", type=Path, default=PDK)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--temp", type=float, default=27)
    parser.add_argument("--seed", type=int, default=0, help="positive seed selects tt_mm")
    args = parser.parse_args()
    if not math.isfinite(args.temp) or args.seed < 0:
        parser.error("expected finite temperature and nonnegative seed")
    lib = (args.pdk_root.expanduser() / "sky130A/libs.tech/ngspice/sky130.lib.spice").resolve(strict=True)
    args.out.mkdir(parents=True, exist_ok=True)
    dest = Path(tempfile.mkdtemp(prefix="serial-", dir=args.out)).resolve()
    print(dest, flush=True)
    serial: list[tuple[int, float]] = []
    clock: list[tuple[int, float]] = []
    apply: list[tuple[int, float]] = []
    for i, code in enumerate(CODES):
        ns = i * 1000
        serial.extend([(ns + 5, 1.8 * (code >> 1)), (ns + 35, 1.8 * (code & 1))])
        clock.extend([(ns + 15, 1.8), (ns + 25, 0), (ns + 45, 1.8), (ns + 55, 0)])
        if i:
            apply.append((ns, 0))
        apply.append((ns + 65, 1.8))
    inputs = "\n".join([pwl("serial", 0, serial), pwl("clk", 0, clock), pwl("apply", 0, apply)])
    deck = f'''Serial reconfiguration on the same physical pair
.lib "{lib}" {"tt_mm" if args.seed else "tt"}
.option scale=1u seed={args.seed or 1}
.param buf_input_scale=.55
.temp {args.temp}
.include "cells.spice"
.include "phase_io.spice"
.include "rev1_edge.spice"
Vdd vdd 0 1.8
Vbias vb 0 .72
Vk vk 0 .74
{inputs}
Xa ap an aqp aqn vb 0 0 vdd 0 0 vdd 0 diff_ring_osc4
Xb bp bn bqp bqn vb 0 0 vdd 0 0 vdd 0 diff_ring_osc4 freq_scale=1.05
Xe ap an aqp aqn bp bn bqp bqn serial clk apply vk vdd 0 rev1_edge
.ic v(ap)=1.45 v(an)=.55 v(bp)=1.42 v(bn)=.60
.tran .45n 5u uic
.control
run
set wr_singlescale
wrdata wave.txt v(ap,an) v(bp,bn) v(xe.hi) v(xe.lo) v(xe.bias)
quit
.endc
.end
'''
    rows = simulate(dest, deck, "phase_io.spice", "cells.spice", "rev1_edge.spice")
    results = []
    for i, code in enumerate(CODES):
        sub = window(rows, (i + 0.6) * 1e-6, (i + 1) * 1e-6)
        _, a, b, hi, lo, bias = zip(*sub, strict=True)
        ea, eb = (rising_edges(sub, col) for col in (1, 2))
        fa, fb = frequency(ea), frequency(eb)
        angles = phase_leads(ea, eb, sub[0][0])
        target = (0, 0, 180, 90)[code]
        worst = max(abs((a - target + 180) % 360 - 180) for a in angles)
        levels = all(min(v) > 1.6 if bit else max(v) < 0.2 for v, bit in ((hi, code >> 1), (lo, code & 1)))
        bias_ok = min(bias) > 0.70 if code else max(bias) < 0.04
        swing = min(max(a) - min(a), max(b) - min(b))
        ok = bool(
            levels and bias_ok and swing >= 0.6 and (not code or (worst <= 15 and abs(fb / fa - 1) <= 0.01))
        )
        results.append(
            {
                "temp_C": args.temp,
                "seed": args.seed,
                "epoch": i,
                "code": f"{code:02b}",
                "stored_rails_valid": levels,
                "tail_valid": bias_ok,
                "min_Vpp": swing,
                "A_MHz": fa,
                "B_MHz": fb,
                "worst_phase_error_deg": worst if code else None,
                "qualified": ok,
            }
        )
    with (dest / "results.csv").open("w") as fp:
        w = csv.DictWriter(fp, fieldnames=results[0])
        w.writeheader()
        w.writerows(results)
    for result in results:
        print(result)
    return int(not all(r["qualified"] for r in results))


if __name__ == "__main__":
    raise SystemExit(main())
