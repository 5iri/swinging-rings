"""Replay the ring's input at a digital tracker. Only power, reset, input and a reference clock enter."""

import argparse
import json
from bisect import bisect_left
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from pathlib import Path

from run_sky130 import (
    PDK,
    SPICE,
    TECH,
    Row,
    Rows,
    average,
    rising_edges,
    simulate,
    window,
)
from speed import END, GAP, Case, clocks, pulse_quality
from timing import DRIFTS, pulse_train
from tracker_power import connect, extract, map_core

Gate = tuple[str, dict[str, str]]
# The digital counter requires no analog precharge. Start it eight periods later.
START = 320


def interface(bits: int = 5) -> list[Gate]:
    if bits not in (4, 5):
        raise ValueError("timer needs 16 or 32 slots")
    top = bits - 1
    gates: list[Gate] = []

    def cell(name: str, **signals: str) -> None:
        gates.append(("sky130_fd_sc_hd__" + name, signals))

    def logic(kind: str, out: str, *inputs: str) -> None:
        output = "Y" if kind in ("xnor2_1", "inv_1") else "X"
        ports = "ABCD"[: len(inputs)]
        cell(kind, **{output: out}, **dict(zip(ports, inputs, strict=True)))

    def register(q: str, d: str, clock: str) -> None:
        cell("dfrtp_1", RESET_B="ready", Q=q, CLK=clock, D=d)

    def toggle(q: str, clock: str) -> None:
        cell("dfrbp_1", RESET_B="ready", Q=q, CLK=clock, D=q + "n", Q_N=q + "n")

    # Each rising edge toggles a Gray bit. Each falling edge clocks the next divider.
    # In one 40 ns turn the bus visits every code, one bit changing at a time.
    div = ["master", *(f"div{i}" for i in range(1, top)), f"g{top}"]
    for i in range(top):
        # Earlier taps traverse fewer dividers. Match each skipped stage with a delay cell.
        tap = f"g{i}" if i == top - 1 else f"tap{i}"
        toggle(tap, div[i])
        for j in range(i + 1, top):
            delayed = f"g{i}" if j == top - 1 else f"tap{i}d{j}"
            logic("dlygate4sd3_1", delayed, tap)
            tap = delayed
        q = div[i + 1]
        cell("dfbbn_1", SET_B="dd", RESET_B="ready", Q=q, Q_N=q + "n", D=q + "n", CLK_N=div[i])

    # Capture the clock code and remember that an input has arrived.
    for i in range(bits):
        register(f"cap{i}", f"g{i}", "tick")
    toggle("arrive", "tick")
    register("live", "dd", "tick")
    register("accepted", "arrive", "clk")
    cell("dfrbp_1", Q="started", Q_N="first", D="dd", RESET_B="ready", CLK="clk")
    logic("xor2_1", "valid", "arrive", "accepted")

    # Half a turn from the last sample, the two high Gray bits are inverted.
    # This comparison keeps clocking the tracker every 40 ns through a gap.
    for i in range(bits):
        logic("xor2_1" if i >= top - 1 else "xnor2_1", f"hit{i}", f"cap{i}", f"g{i}")
    logic(f"and{top-1}_1", "hs", *(f"hit{i}" for i in range(top - 1)))
    logic("and4_1", "go", "live", "hs", f"hit{top-1}", f"hit{top}")
    logic("clkbuf_8", "clk", "go")

    # Decode the captured Gray code and convert the prediction back to Gray.
    logic("buf_1", f"sample{top}", f"cap{top}")
    for i in range(top):
        logic("xor2_1", f"sample{i}", f"sample{i + 1}", f"cap{i}")
        logic("xor2_1", f"want{i}", f"prediction{i}", f"prediction{i + 1}")

    # Pulse for one slot. Keep the pin low while the prediction changes.
    for i in range(bits):
        logic("xnor2_1", f"same{i}", f"want{i}" if i < top else f"prediction{top}", f"g{i}")
    logic("inv_1", "permit", "clk")
    logic(f"and{top}_1", "ls", *(f"same{i}" for i in range(top - 1)), "permit")
    logic("and4_2", "q", f"same{top-1}", f"same{top}", "ls", "started")
    return gates


def attach_io(core: str, out: Path, hd: Path, bits: int = 5) -> str:
    gates = interface(bits)
    cells = extract(out, hd, sorted({kind for kind, _ in gates}))
    defs = [d for d in cells.values() if d not in core]
    if any(d.splitlines()[0] in core for d in defs):
        raise ValueError("inconsistent standard cell extraction")
    lines = [connect(f"Xio{i}", cells[k], pins) for i, (k, pins) in enumerate(gates)]
    fingers = sum(cells[k].count("\nX") for k, _ in gates)
    print(f"Plus {len(lines)} cells, {fingers} MOS fingers in the pulse interface", flush=True)
    return "\n".join([*defs, core, *lines])


def bench(circuit: str, ticks: Sequence[float], step: float, bits: int = 5) -> str:
    period = 80 / (1 << bits)
    models = (TECH / "ngspice/sky130.lib.spice").resolve()
    analog = "v(dd) i(Vdd) v(tick) i(Vin) v(master) i(Vmaster) v(ready) i(Vready)"
    probes = " ".join(f"v({name}{i})" for name in ("g", "sample", "prediction") for i in range(bits))
    waves = f"{analog} v(q) v(clk) v(first) v(valid) {probes}"
    return f"""Pulse to pulse. No external timestamps, target, end flag or forecast strobes.
.lib "{models}" tt
.option scale=1u seed=1 reltol=.0001 vntol=1e-6 abstol=1e-13
.temp 27
{circuit}
Vdd dd 0 PWL(0 0 5n 1.8)
Vready ready 0 PWL(0 0 8n 0 8.5n 1.8)
Vmaster master 0 PULSE(0 1.8 9.9n .2n .2n {period / 2 - .2:g}n {period:g}n)
Vin tick 0 {pulse_train(ticks)}
Cload q 0 5f
.save {waves}
.tran {step}n {ticks[-1] + END:.8f}n
.control
run
set wr_singlescale
set numdgt=12
wrdata wave.txt {waves}
quit
.endc
.end
"""


def metered(deck: str, bits: int = 5) -> str:
    """Measure the divider, calculation and interface separately with zero-volt sources."""
    # The first cells are pairs of toggle registers plus a triangle of delay cells.
    stages = bits - 1
    timer_count = 2 * stages + stages * (stages - 1) // 2
    branches = ("timer", "math", "pins")
    probes = " ".join(f"i(V{name})" for name in branches)
    definitions, instances = deck.rsplit(".ends\n", 1)
    lines = [definitions + ".ends"]
    for line in instances.splitlines():
        if line.startswith("X"):
            name, *wires = line.split()
            rail = "math"
            if name.startswith("Xio"):
                rail = "timer" if int(name[3:]) < timer_count else "pins"
            if wires.count("dd") < 2:
                raise ValueError(f"{name} missing power connections")
            line = " ".join([name, *("dd" + rail if w == "dd" else w for w in wires)])
        elif line.startswith("Vdd "):
            lines.extend(f"V{name} dd dd{name} 0" for name in branches)
        elif line.startswith(".save "):
            line += " " + probes
        elif line.startswith("wrdata wave.txt "):
            lines.append("wrdata branches.txt " + probes)
        lines.append(line)
    return "\n".join(lines) + "\n"


def early_late(samples: Sequence[int], slots: int = 16) -> list[int]:
    """Correct by one step in the observed direction. A silent input leaves the speed unchanged."""
    if not samples or slots not in (16, 32) or any(x not in range(slots) for x in samples):
        raise ValueError("expected captured positions in a 16- or 32-slot turn")
    phase = samples[0] * 16 + 8
    speed = 0
    answers = [samples[0]]
    for x in [*samples[1:], *([None] * (GAP - 1))]:
        error = 0 if x is None else (x - answers[-1] + slots // 2) % slots - slots // 2
        direction = (error > 0) - (error < 0)
        phase += speed + 8 * direction
        speed = min(max(-slots, speed + direction), slots - 1)
        answers.append(phase // 16 % slots)
    return answers


def phase_words(samples: Sequence[int]) -> list[int]:
    """Unwrapped phase in 1/1024 turns, before rounding the output to a slot."""
    phase = samples[0] * 32
    speed = 0
    words = [phase]
    for x in [*samples[1:], *([None] * (GAP - 1))]:
        slot = (phase + 16) // 32
        err = (x - slot + 16) % 32 - 16 if x is not None else 0
        speed += err
        phase += speed + 8 * err
        words.append(phase)
    return words


def forecast(samples: Sequence[int]) -> list[int]:
    return [(p + 16) // 32 % 32 for p in phase_words(samples)]


def decode(bits: Sequence[float]) -> int:
    if any(0.36 < value < 1.44 for value in bits):
        raise ValueError("weak logic level")
    return sum(1 << i for i, v in enumerate(bits) if v >= 1.44)


@dataclass(frozen=True)
class Readout:
    edges: list[float]
    samples: list[int]
    predictions: list[int]
    updates: list[float]
    active: float
    silent: float
    bad_windows: list[int]
    total_pj: float


def measure(rows: Rows, ticks: Sequence[float]) -> Readout:
    if not rows or len(rows[0]) not in (25, 28) or abs(rows[-1][0] * 1e9 - ticks[-1] - END) > 0.001:
        raise ValueError("incomplete trace")
    for t, observed in zip(ticks, rising_edges(rows, 3, 0.9), strict=True):
        if abs(observed * 1e9 - t) > 0.001:
            raise ValueError("input pulse moved")
    gap = ticks[-1] + 20
    ns = [r[0] * 1e9 for r in rows]
    if any(abs(r[3]) > 1e-5 for r in rows[bisect_left(ns, gap + 0.251) :]):
        raise ValueError("input moved in silence")
    clocks_ns = [t * 1e9 for t in rising_edges(rows, 10, 0.9)]
    count = len(ticks) + GAP - 1
    if len(clocks_ns) not in (count, count + 1):
        raise ValueError(f"{len(clocks_ns)} update edges")
    bits = (len(rows[0]) - 13) // 3
    samples = []
    output = []
    for i, t in enumerate(clocks_ns):
        instant = ticks[i] if i < len(ticks) else ticks[-1] + 40 * (i + 1 - len(ticks))
        if abs(t - instant - 20) > 4:
            raise ValueError(f"unexpected time for update {i}")
        r = rows[bisect_left(ns, t - 1)]
        if decode(r[11:13]) != int(i == 0) + 2 * int(i < len(ticks)):
            raise ValueError(f"bad internal controls at update {i}")
        if i == count:
            # A final update may occur at the stop time. It forecasts the ninth missing pulse.
            break
        if i < len(ticks):
            samples.append(decode(r[-2*bits:-bits]))
        output.append(decode(rows[bisect_left(ns, t + 10)][-bits:]))

    def power(r: Row) -> float:
        return -1e6 * sum(r[i] * r[i + 1] for i in range(1, 9, 2))

    active = window(rows, (ticks[0] - 0.25) * 1e-9, gap * 1e-9)
    quiet = window(rows, gap * 1e-9, rows[-1][0])
    edges, _, _, bad = pulse_quality(rows, ticks, 1.8, 9)
    return Readout(
        edges,
        samples,
        output,
        clocks_ns,
        average(active, power),
        average(quiet, power),
        bad,
        average(rows, power) * rows[-1][0] * 1e6,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--hd", type=Path, default=PDK / "sky130A/libs.ref/sky130_fd_sc_hd")
    parser.add_argument("--coarse", action="store_true", help="use a 200 MHz timer and only the direction of the error")
    args = parser.parse_args()
    hd = args.hd.resolve()
    bits = 4 if args.coarse else 5
    rtl = "coarse/tracker.sv" if args.coarse else "slot_tracker.sv"
    core = map_core(args.out / "core", hd, SPICE.parent / "sim" / rtl)
    circuit = attach_io(core, args.out / "io", hd, bits)
    jobs = [(1000, d, 0.125) for d in DRIFTS] + [(None, 0.0, 0.125), (1000, -0.02, 0.0625)]
    for i, (seed, d, step) in enumerate(jobs):
        ticks, truth = clocks(Case(seed, d))
        times = [t - START for t in ticks]
        folder = args.out / f"run-{i}"
        deck = bench(circuit, times, step, bits)
        result = measure(simulate(folder, metered(deck, bits) if args.coarse else deck), times)
        expected = early_late(result.samples) if args.coarse else forecast(result.samples)
        if result.predictions != expected:
            raise ValueError("sampled output differs from the discrete rule")
        edges = result.edges
        errors = [x + START - y for x, y in zip(edges, truth, strict=False)]
        report = {"seed": seed, "drift": d, "step": step, "errors": errors, **asdict(result)}
        (folder / "result.json").write_text(json.dumps(report, indent=2) + "\n")
        print(
            i, len(edges), "edges", errors, "ns", result.total_pj, "pJ, bad", result.bad_windows, flush=True
        )


if __name__ == "__main__":
    main()
