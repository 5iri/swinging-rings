"""Wire the XOR input and output ports to transistor muxes and one physical DFF."""

import bisect
import itertools
import math
import re
from collections.abc import Sequence
from pathlib import Path

from run_sky130 import rising_edges


def connect(deck: str, reverse: bool, isolate_inputs: bool = False) -> str:
    bus = "inputbus" if isolate_inputs else "o0_i"
    for name, times, levels in (
        ("a", (0, 1698, 1700, 3300), (0, 0, 1, 1)),
        ("b", (0, 898, 900, 1698, 1700, 2498, 2500, 3300), (0, 0, 1, 1, 0, 0, 1, 1)),
    ):
        points = " ".join(f"{t}n {1.8 * (v ^ reverse):g}" for t, v in zip(times, levels, strict=True))
        for source, replacement in (
            (f"Vin{name}_fwd", f"Vsel{name} sel_{name} 0 PWL({points})"),
            (f"Bin{name}", ""),
        ):
            deck, count = re.subn(rf"(?m)^{source} .*$", replacement, deck)
            if count != 1:
                raise ValueError(f"missing {source}")
        for rail, other in [("p", "n"), ("n", "p")]:
            out = {"a": 1, "b": 2}[name]
            line = f"Xm{name}{rail} {bus}{rail} {bus}{other} sel_{name} o{out}_i{rail} vdd vss phase_mux"
            deck, count = re.subn(rf"(?m)^B{name}_{rail} .*$", line, deck)
            if count != 1:
                raise ValueError("missing XOR mux")
    if isolate_inputs:
        deck = deck.replace(
            ".control",
            "Xinputdriver rip rin inputbusp inputbusn vbias vdd vss diff_iso_buf\n.control",
            1,
        )
    return deck.replace(
        ".control",
        """.include "phase_io.spice"
Xsampleclock o0_qp o0_qn sampleclk vdd vss phase_sense
Xsamplebit out_n out_p sampleclk xorbit vdd vss phase_readout
Cbit xorbit vss 4f
.control""",
        1,
    )


def add_settle_time(deck: str, extra_ns: float) -> str:
    """Keep ramp and reset durations, and insert time at full injection before scoring."""

    def later(match: re.Match[str]) -> str:
        value = float(match[1])
        # The annealing ramp must reach its plateau at the originally scheduled
        # instant. Circuit events after it and all start-of-readout measures move.
        prior = sum(value > 560 + i * 800 for i in range(4))
        if value in (560, 1360, 2160, 2960) and deck[max(0, match.start() - 5) : match.start()].endswith(
            ("from=", "td=")
        ):
            prior += 1
        return f"{value + prior * extra_ns:g}n"

    return re.sub(r"(?<![A-Za-z0-9_.])(\d+(?:\.\d+)?)n\b", later, deck)


def samples(
    path: Path, reference_frequencies: Sequence[float], extra_ns: float = 0
) -> list[dict[str, int]]:
    rows = [tuple(map(float, line.split())) for line in path.read_text().splitlines()]
    if not rows or any(len(r) != 3 or not all(map(math.isfinite, r)) for r in rows):
        raise ValueError("missing XOR clock or output")
    times, _, values = zip(*rows, strict=True)
    edges = rising_edges(rows, 1, 0.9)
    results = []
    for i, truth in enumerate((0, 1, 1, 0)):
        start = (560 + 800 * i + (i + 1) * extra_ns) * 1e-9
        end = start + 320e-9
        these = [e for e in edges if start <= e and e + 2e-9 <= end]
        readings = [values[bisect.bisect_left(times, e + 2e-9)] for e in these]
        good = sum(v >= 1.62 if truth else v <= 0.18 for v in readings)
        period = 1e-6 / reference_frequencies[i]
        covered = bool(
            len(these) >= 3
            and these[0] - start <= 1.5 * period
            and end - these[-1] <= 1.5 * period + 2e-9
            and all(0.5 * period < b - a < 1.5 * period for a, b in itertools.pairwise(these))
        )
        results.append(
            {
                "truth": truth,
                "samples": len(these),
                "correct": good,
                "clock_covered": covered,
                "passed": covered and good == len(these),
            }
        )
    return results
