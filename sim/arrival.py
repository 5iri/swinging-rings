"""Exactly four simultaneous updates, with every output four links away.

Before the input reaches a ring its angle is known. On first arrival only
neighbors one link closer can change that angle. Calculate the fixed part
once, then evaluate four forward passes on just those neighbors.
"""

from __future__ import annotations

from typing import NamedTuple

import numpy as np
from numpy.typing import NDArray

Vector = NDArray[np.float64]
Indices = NDArray[np.intp]


class Stage(NamedTuple):
    dest: Indices  # Physical site numbers reached in this round.
    source: Indices  # Which row of the previous round each link uses.
    target: Indices  # Sorted row numbers in this round.
    starts: Indices
    weight: Vector
    shift: Vector
    offset: Vector

    def mix(self, previous: Vector) -> Vector:
        delta = previous[self.source] - self.shift[self.target, None]
        signals = self.weight[:, None] * np.sin(delta)
        return np.asarray(np.add.reduceat(signals, self.starts, axis=0), dtype=np.float64)


def first_arrivals(k: Vector, speed: Vector, write: list[int]) -> list[Stage]:
    """Compile the trained four-update model once. The continuous model has no such cutoff."""
    stages: list[Stage] = []
    q = np.zeros_like(speed)
    front = np.asarray(write, dtype=np.intp)
    seen = np.zeros(len(q), dtype=bool)
    for _ in range(4):
        seen[front] = True
        dest = np.flatnonzero(~seen & (k[:, front] != 0).any(1))
        if not len(dest):
            raise ValueError("The model requires a four-link path")
        target, source = np.nonzero(k[np.ix_(dest, front)])
        weights = k[dest[target], front[source]] / 4
        # This run starts with every angle zero and is independent of any input.
        after = q + (speed + (k * np.sin(q[None, :] - q[:, None])).sum(1)) / 4
        starts = np.flatnonzero(np.r_[True, np.diff(target) != 0])
        step = Stage(dest, source, target, starts, weights, q[dest], after[dest])
        fixed = step.offset - step.mix(q[front, None])[:, 0]
        stages.append(step._replace(offset=fixed))
        front, q = dest, after
    return stages


def read_once(stages: list[Stage], angles: Vector) -> Vector:
    """One batch, with eight inputs per stack. Keep just the previous round."""
    state = angles.T.copy()
    for stage in stages:
        state = stage.offset[:, None] + stage.mix(state)
    return state.T
