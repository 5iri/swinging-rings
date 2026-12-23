"""Train the fixed 16- or 64-ring program and check one eight-bit input in SKY130A.

Run from the project root with NumPy, ngspice and a SKY130A PDK.
Example: python spice/inference.py 144
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import NamedTuple

import numpy as np
from run_sky130 import SPICE, TECH, simulate

sys.path.insert(0, str(SPICE.parent / "sim"))
from learn import WRITES, Classifier, trained


# Both settings were selected with sixteen calibration inputs and no digit labels.
class Setup(NamedTuple):
    bias: float
    strobe: float
    invert: bool = False


FLAT = Setup(0.665, 67.5)
STACK = Setup(0.69, 66.5, False)


class Reading(NamedTuple):
    word: int
    ns: float
    pj: float


def load(stack: bool = False) -> Classifier:
    return trained("cube" if stack else "bits")[0]


def program(model: Classifier) -> list[int]:
    links, _ = model.links()
    return [int(s) for s in np.sign(links[model.mask])]


def build(model: Classifier, word: int, setup: Setup = FLAT) -> str:
    """Set the input rings, release the two groups, then read the other eight rings."""
    if not 0 <= word <= 255:
        raise ValueError("One byte required")
    count = len(model.mask)
    receivers = model.read[:8]
    if not model.binary:
        raise ValueError("A binary program is required")
    t = setup.strobe
    pulse = f"PWL(0 0 {t:g}n 0 {t + 0.25:g}n 1.8)" if t else "0"
    deck = [
        f"""One trained tile, input {word}
.lib "{(TECH / "ngspice/sky130.lib.spice").resolve()}" tt
.option scale=1u seed=1 seedinfo reltol=2e-4 vntol=1e-6 abstol=1e-13
.temp 27
.param buf_input_scale=.55
.include "cells.spice"
.include "phase_io.spice"
Vdd dd 0 PWL(0 0 5n 1.8)
Vvb vb 0 PWL(0 0 5n .72)
Vwr wr 0 PWL(0 0 5n 1.8 20n 1.8 20.5n 0)
Vrd rd 0 PWL(0 0 5n 1.8 31.5n 1.8 32n 0)
Vvk vk 0 PWL(0 0 32n 0 33n {setup.bias})
Xwr wr wrb dd 0 phase_inv
Xrd rd rdb dd 0 phase_inv
Xclock1 pulse mid dd 0 phase_inv
Xclock2 mid clk dd 0 phase_inv
Cclk clk 0 4f
Vpulse pulse 0 {pulse}"""
    ]
    for i, j in enumerate(WRITES):
        volts = 1.8 * ((word >> (7 - i)) & 1)
        deck.extend(
            [
                f"Va{i} a{i} 0 PWL(0 0 5n {volts})",
                f"Xn{i} a{i} an{i} dd 0 phase_inv",
                f"Xp{i} an{i} ap{i} dd 0 phase_inv",
                f"Xo{j} p{j} n{j} qp{j} qn{j} vb 0 wr wrb ap{i} an{i} dd 0 diff_ring_osc4",
            ]
        )
    for j in range(count):
        if j in WRITES:
            continue
        deck.append(f"Xo{j} p{j} n{j} qp{j} qn{j} vb 0 rd rdb dd 0 dd 0 diff_ring_osc4")
        if j in receivers:
            deck.extend(
                [
                    f"Xs{j} p{j} n{j} d{j} dd 0 phase_sense",
                    f"Xd{j} d{j} clk bit{j} dd 0 phase_dff",
                    f"Cbit{j} bit{j} 0 4f",
                ]
            )
    unused = [8 if count == 16 else 10] * count
    for (i, j), sign in zip(np.argwhere(model.mask), program(model), strict=True):
        if sign:
            unused[i] -= 1
            unused[j] -= 1
            kind = "plus" if sign > 0 else "minus"
            deck.append(f"Xe{i}_{j} p{i} n{i} p{j} n{j} vk dd 0 coupler_{kind}")
    for i, free in enumerate(unused):
        if free:
            deck.extend(f"C{s}{i} {s}{i} 0 {2 * free}f" for s in "pn")
    pins = ["v(clk)", *(f"v(d{i})" for i in receivers), *(f"v(bit{i})" for i in receivers)]
    sources = ["dd", "vb", "wr", "rd", "vk", "pulse", *(f"a{i}" for i in range(8))]
    pins.extend(f"v({s}) i(V{s})" for s in sources)
    save = [*pins, *(f"v(p{i}) v(n{i})" for i in range(count))]
    pins.extend(f"v(p{i},n{i})" for i in range(count))
    deck.append(f""".save {" ".join(save)}
.tran 0.2n {t + 6 if t else 166:g}n
.control
set wr_singlescale
set numdgt=11
run
wrdata wave.txt {" ".join(pins)}
destroy $curplot
quit
.endc
.end
""")
    return "\n".join(deck)


def measure(word: int, rows: list[tuple[float, ...]], setup: Setup = FLAT) -> Reading:
    a = np.asarray(rows)
    if a.ndim != 2 or len(a) < 2 or a.shape[1] not in (62, 110) or not np.isfinite(a).all():
        raise ValueError("Malformed transient")
    t = a[:, 0] * 1e9
    if t[0] != 0 or abs(t[-1] - setup.strobe - 6) > 1e-6 or np.any(np.diff(t) <= 0):
        raise ValueError("Incomplete transient")
    bits = np.unpackbits(np.uint8(word))
    near = a[t.searchsorted(19), 46:][WRITES]
    if not np.allclose(a[-1, 30:46:2], bits * 1.8) or not np.array_equal(near > 0, bits):
        raise ValueError("Input was not written")
    (i,) = np.flatnonzero((a[:-1, 1] < 0.9) & (a[1:, 1] >= 0.9))
    at = float(np.interp(0.9, a[i : i + 2, 1], t[i : i + 2])) + 3
    if not setup.strobe + 3 < at < setup.strobe + 5:
        raise ValueError("Unexpected sample time")
    q = a[:, 10:18]
    limits = np.array([np.interp([at - 0.5, at + 0.5], t, col) for col in q.T])
    read = np.vstack((limits.T, q[np.abs(t - at) <= 0.5]))
    high = np.all(read > 1.62, axis=0)
    if not np.all(high | np.all(read < 0.18, axis=0)):
        raise ValueError("Unstable register")
    # Only the fourteen sources supply current. The remaining probes measure voltage.
    watts = -(a[:, 18:46:2] * a[:, 19:46:2]).sum(axis=1)
    pj = np.r_[0, np.cumsum(500 * (watts[1:] + watts[:-1]) * np.diff(t))]
    return Reading(
        int(np.packbits(high)[0]) ^ (255 if setup.invert else 0), at, float(np.interp(at, t, pj))
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=int, help="Integer from 0 to 255")
    parser.add_argument("--stack", action="store_true", help="Use one four-layer array")
    args = parser.parse_args()
    word: int = args.input
    setup = STACK if args.stack else FLAT
    if not 0 <= word <= 255:
        parser.error("Input must be 0 to 255")
    folder = Path(".local") / ("stack-word" if args.stack else "one-word") / f"{word:03}"
    folder.parent.mkdir(parents=True, exist_ok=True)
    print("Training on MNIST-1D", flush=True)
    model = load(args.stack)
    goal = model.table()[word]
    print(f"Input {word:08b}, target {goal:08b}. Checking the registers in {folder}", flush=True)
    rows = simulate(folder, build(model, word, setup), "cells.spice", "phase_io.spice")
    result = measure(word, rows, setup)
    print(f"Read {result.word:08b} at {result.ns:.3f} ns, {result.pj:.3f} pJ")
    print(f"{(result.word ^ goal).bit_count()} of 8 bits differ")


if __name__ == "__main__":
    main()
