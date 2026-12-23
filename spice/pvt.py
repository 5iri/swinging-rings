"""Operating conditions and energy accounting shared by the circuit comparisons."""

from itertools import pairwise, product
from typing import NamedTuple

import numpy as np
from numpy.typing import NDArray
from run_sky130 import TECH

Wave = NDArray[np.float64]


class Corner(NamedTuple):
    model: str = "tt"
    temp: int = 27
    vdd: float = 1.8
    seed: int = 13

    def setup(self) -> str:
        return f""".lib "{TECH}/ngspice/sky130.lib.spice" {self.model}
.option scale=1u seed={self.seed} seedinfo reltol=2e-4 vntol=1e-6 abstol=1e-13
.temp {self.temp}
.include "phase_io.spice"
Vdd dd 0 {self.vdd}"""


PVT = [
    Corner(model, temp, dd)
    for model, temp, dd in product(("tt", "ss", "ff", "sf", "fs"), (-40, 27, 85), (1.71, 1.8, 1.89))
]

CORNERS = (
    PVT
    + [Corner("tt_mm", seed=i) for i in range(1, 33)]
    + [
        Corner(model, temp, dd, i)
        for model, temp, dd in (("ss_mm", 85, 1.71), ("ff_mm", -40, 1.89))
        for i in range(1, 9)
    ]
)


def source(name: str, points: list[tuple[float, float]]) -> str:
    if any(b[0] <= a[0] for a, b in pairwise(points)):
        raise ValueError(f"{name} times are out of order")
    return f"V{name} {name} 0 PWL(" + " ".join(f"{t:g}n {v:.9g}" for t, v in points) + ")"


def power(wave: Wave, first_pin: int) -> Wave:
    """Watts delivered by all simulated sources, counting energy returned to them."""
    return np.asarray(-(wave[:, first_pin::2] * wave[:, first_pin + 1 :: 2]).sum(axis=1))


def energy(wave: Wave, first_pin: int, end_ns: float) -> Wave:
    """Cumulative net energy from all (V, I) source pairs, in pJ. Raw times in seconds."""
    t = wave[:, 0] * 1e9
    if (
        not np.isfinite(wave).all()
        or t[0] != 0
        or abs(t[-1] - end_ns) > 1e-5
        or not np.all(np.diff(t) > 0)
        or (wave.shape[1] - first_pin) % 2
    ):
        raise ValueError("Incomplete transient or unpaired supply columns")
    w = power(wave, first_pin)
    return np.concatenate(([0.0], np.cumsum((w[1:] + w[:-1]) * np.diff(t) * 500)))


def rising(t: Wave, v: Wave, threshold: float) -> Wave:
    j = np.flatnonzero((v[:-1] < threshold) & (v[1:] >= threshold))
    return t[j] + (t[j + 1] - t[j]) * (threshold - v[j]) / (v[j + 1] - v[j])


def level(values: Wave, dd: float) -> int | None:
    """One legal logic level throughout the observation, or no reliable bit."""
    if len(values) and values.min() > 0.9 * dd:
        return 1
    if len(values) and values.max() < 0.1 * dd:
        return 0
    return None
