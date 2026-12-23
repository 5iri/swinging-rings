"""Characterize SKY130A receiver loading, clocked capture and DFF timing."""

import argparse
import bisect
import csv
import math
import re
import tempfile
from pathlib import Path
from typing import TypedDict

from run_sky130 import INIT, PDK, SPICE, Row, Rows, execute, rising_edges


class Capture(TypedDict):
    test: str
    data_rise: int
    q_rise: int
    offset_ps: int
    capture: bool
    cq_ps: float | None
    within_pushout: bool


SLEW_NS = 0.2
OFFSETS_PS = [-2000, *range(-240, 421, 20), 2000]


def tone(rows: Rows, col: int) -> float:
    edges = rising_edges(rows, col)
    if len(edges) < 4:
        raise ValueError("insufficient ring cycles")
    return 1e-6 * (len(edges) - 1) / (edges[-1] - edges[0])


def simulate(root: Path, name: str, common: str, circuit: str, transient: str, signals: str) -> list[Row]:
    folder = root / name
    folder.mkdir()
    (folder / ".spiceinit").write_text(INIT)
    deck = f"""{name}
{common}
{circuit}
.tran {transient} uic
.control
run
set wr_singlescale
wrdata wave.dat {signals}
quit
.endc
.end
"""
    (folder / "bench.spice").write_text(deck)
    log = execute(folder)
    with (folder / "wave.dat").open() as f:
        rows = [tuple(map(float, line.split())) for line in f]
    count = re.findall(r"No\. of Data Rows\s*:\s*(\d+)", log)
    if not rows or not count or len(rows) != int(count[-1]):
        raise ValueError(f"Incomplete recording in {folder}/wave.dat")
    if any(not all(map(math.isfinite, row)) for row in rows):
        raise ValueError("invalid samples")
    return rows


def ring_test(root: Path, name: str, common: str) -> dict[str, float]:
    parts = ["Vbias vb 0 0.72"]
    for i in range(3):
        parts += [
            f"Xo{i} p{i} n{i} qp{i} qn{i} vb 0 0 vdd 0 0 vdd 0 diff_ring_osc4",
            f".ic v(p{i})=1.4 v(n{i})=0.6 v(qp{i})=1 v(qn{i})=1",
        ]
    parts.append("""Xone p1 n1 clk_bench q1 vdd 0 phase_readout
Vbench clk_bench 0 PULSE(0 1.8 5n 0.2n 0.2n 14n 30n)
Xs p2 n2 data vdd 0 phase_sense
Xclk qp2 qn2 clk vdd 0 phase_sense
Xconfig cfg_data cfg_clk select vdd 0 phase_dff
Vcfg cfg_data 0 PWL(0 0 490n 0 490.2n 1.8)
Vwrite cfg_clk 0 PWL(0 0 50n 0 50.2n 1.8 60n 1.8 60.2n 0 540n 0 540.2n 1.8 550n 1.8 550.2n 0)
Xinv data db vdd 0 phase_inv
Xmux data db select selected vdd 0 phase_mux
Xread selected clk q vdd 0 phase_dff
Cload q 0 5f""")
    rows = simulate(
        root,
        name,
        common,
        "\n".join(parts),
        "0.2n 1u",
        "v(p0,n0) v(p1,n1) v(p2,n2) v(clk) v(q) v(select) v(selected)",
    )
    if rows[-1][0] < 0.999e-6:
        raise ValueError("incomplete ring transient")
    tail = [r for r in rows if r[0] >= 300e-9]
    f0, f1, f2 = [tone(tail, col) for col in (1, 2, 3)]
    times = [r[0] for r in rows]
    counts = [0, 0]
    bad = 0
    for edge in rising_edges(tail, 4, 0.9):
        if 520e-9 < edge < 565e-9 or edge > 995e-9:
            continue
        inverted = int(edge > 565e-9)
        at_d = rows[bisect.bisect_left(times, edge - 1e-9)]
        at_q = rows[bisect.bisect_left(times, edge + 2e-9)]
        counts[inverted] += 1
        # Q rising crosses after I rising: its clock samples near the positive I peak.
        rails = (at_d[6], at_d[7], at_q[5])
        expected = (inverted, 1 - inverted, 1 - inverted)
        if any((v < 1.62 if bit else v > 0.18) for v, bit in zip(rails, expected, strict=True)):
            bad += 1
    if min(counts) < 3:
        raise ValueError("insufficient samples in either config state")
    return {
        "bare_MHz": f0,
        "one_MHz": f1,
        "two_MHz": f2,
        "one_pull_pct": 100 * (f1 / f0 - 1),
        "two_pull_pct": 100 * (f2 / f0 - 1),
        "normal_samples": counts[0],
        "inverted_samples": counts[1],
        "sample_errors": bad,
    }


def mux_test(root: Path, name: str, common: str) -> float:
    """Write a two-state differential input selector under an analog capacitive load."""
    circuit = """Vpos p 0 PULSE(0.55 1.70 5n 0.2n 0.2n 9.8n 20n)
Vneg n 0 PULSE(1.70 0.55 5n 0.2n 0.2n 9.8n 20n)
Vcfg d 0 PWL(0 0 21n 0 21.2n 1.8)
Vclk clk 0 PULSE(0 1.8 1n 0.2n 0.2n 4.8n 30n)
Xcfg d clk sel vdd 0 phase_dff
Xp p n sel yp vdd 0 phase_mux
Xn n p sel yn vdd 0 phase_mux
Cp yp 0 20f
Cn yn 0 20f"""
    rows = simulate(root, name, common, circuit, "0.05n 55n", "v(p) v(n) v(sel) v(yp) v(yn)")
    times = [r[0] for r in rows]
    errors = []
    for t in (9, 19, 29, 39, 49):
        r = rows[bisect.bisect_left(times, t * 1e-9)]
        swap = t >= 31
        if r[3] < 1.62 if swap else r[3] > 0.18:
            raise ValueError("configuration DFF failed to retain its word")
        expect_p, expect_n = (r[2], r[1]) if swap else (r[1], r[2])
        errors += [abs(r[4] - expect_p), abs(r[5] - expect_n)]
    return 1e3 * max(errors)


def pwl(name: str, events: list[tuple[float, int]]) -> str:
    level = events[0][1]
    points = [f"0 {level * 1.8}"]
    for t, bit in events[1:]:
        if bit == level:
            continue
        points.extend(
            [
                f"{t - SLEW_NS / 2:.4f}n {1.8 * level}",
                f"{t + SLEW_NS / 2:.4f}n {1.8 * bit}",
            ]
        )
        level = bit
    return f"V{name} {name} 0 PWL(\n+ " + "\n+ ".join(points) + ")"


def timing_test(root: Path, name: str, common: str) -> tuple[list[Capture], dict[str, int]]:
    data: list[tuple[float, int]] = [(0, 0)]
    clk: list[tuple[float, int]] = [(0, 0)]
    tests: list[tuple[str, int, int, float]] = []
    for mode in ("setup", "hold"):
        for bit in (0, 1):
            for offset in OFFSETS_PS:
                base = 16 * len(tests)
                edge = base + 9
                tests.append((mode, bit, offset, edge * 1e-9))
                data.append((base + 1, 1 - bit))
                clk.extend([(base + 3, 1), (base + 5, 0), (edge, 1), (edge + 4, 0)])
                if mode == "setup":
                    data.append((edge - offset / 1000, bit))
                else:
                    data.extend([(edge - 3, bit), (edge + offset / 1000, 1 - bit)])
    circuit = "\n".join(
        [
            pwl("data", data),
            pwl("clk", clk),
            "Xd data clk q vdd 0 phase_dff",
            "Cq q 0 5f",
        ]
    )
    end_ns = 16 * len(tests)
    rows = simulate(root, name, common, circuit, f"20p {end_ns}n 0 20p", "v(q)")
    if rows[-1][0] < (end_ns - 0.1) * 1e-9:
        raise ValueError("incomplete timing transient")
    times = [r[0] for r in rows]
    measurements: list[Capture] = []
    for mode, bit, offset, edge_time in tests:
        s = bisect.bisect_left(times, edge_time - 0.5e-9)
        e = bisect.bisect_right(times, edge_time + 3e-9)
        transitions = rising_edges([(r[0], r[1] if bit else 1.8 - r[1]) for r in rows[s:e]], 1, 0.9)
        pre, post = rows[s][1], rows[e - 1][1]
        good = pre < 0.18 and post > 1.62 if bit else pre > 1.62 and post < 0.18
        tq = (transitions[0] - edge_time) * 1e12 if good and len(transitions) == 1 else None
        measurements.append(
            {
                "test": mode,
                "data_rise": bit if mode == "setup" else 1 - bit,
                "q_rise": bit,
                "offset_ps": offset,
                "capture": tq is not None,
                "cq_ps": tq,
                "within_pushout": False,
            }
        )
    limits = {}
    for mode in ("setup", "hold"):
        for bit in (0, 1):
            group = [r for r in measurements if r["test"] == mode and r["data_rise"] == bit]
            baseline = group[-1]["cq_ps"]
            if baseline is None or baseline <= 0:
                raise ValueError("unconstrained DFF failed to toggle")
            bound = None
            for index in range(len(group) - 1, -1, -1):
                row = group[index]
                delay = row["cq_ps"]
                passed = delay is not None and delay <= baseline * 1.10
                row["within_pushout"] = passed
                if bound is None and not passed:
                    bound = group[index + 1]["offset_ps"]
            limits[f"{mode}_{'rising' if bit else 'falling'}_ps"] = (
                group[0]["offset_ps"] if bound is None else bound
            )
    return measurements, limits


def csv_file(path: Path, rows: list[dict[str, object]]) -> None:
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--temp", nargs="+", type=float, default=[-40, 27, 85])
    p.add_argument("--pdk-root", type=Path, default=PDK)
    args = p.parse_args()
    pdklib = (args.pdk_root.expanduser() / "sky130A/libs.tech/ngspice/sky130.lib.spice").resolve(
        strict=True
    )
    args.out.mkdir(parents=True, exist_ok=True)
    root = Path(tempfile.mkdtemp(prefix="phase-io-", dir=args.out))
    print(root, flush=True)
    summary: list[dict[str, object]] = []
    timing: list[dict[str, object]] = []
    for temp in args.temp:
        if not math.isfinite(temp):
            p.error("temperature must be finite")
        common = f'''.lib "{pdklib}" tt
.option scale=1u
.temp {temp}
.param buf_input_scale=0.55
.include "{SPICE}/cells.spice"
.include "{SPICE}/phase_io.spice"
Vdd vdd 0 1.8'''
        measured = ring_test(root, f"ring-{temp:g}", common)
        measured["analog_mux_max_error_mV"] = mux_test(root, f"mux-{temp:g}", common)
        points, bounds = timing_test(root, f"timing-{temp:g}", common)
        passed = (
            all(abs(measured[k]) < 0.5 for k in ("one_pull_pct", "two_pull_pct"))
            and measured["sample_errors"] == 0
            and measured["analog_mux_max_error_mV"] < 10
        )
        summary.append(dict(temp_C=temp, **measured, **bounds, passed=passed))
        print(summary[-1], flush=True)
        timing.extend(dict(temp_C=temp, **r) for r in points)
        csv_file(root / "summary.csv", summary)
        csv_file(root / "timing.csv", timing)
    return int(not all(r["passed"] for r in summary))


if __name__ == "__main__":
    raise SystemExit(main())
