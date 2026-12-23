"""Bound flat lengths, then check every placement of four intact tiles in a square.

Manhattan length between site centers, measured in horizontal pitches.
No assumptions here about routed wires, capacitance, delay or fabrication.
"""

from itertools import permutations, product
from typing import NamedTuple

import numpy as np
from learn import trained
from numpy.typing import NDArray

Mask = NDArray[np.bool_]
Point = tuple[int, int]


def can_place(neighbors: dict[int, set[int]], budget: int) -> bool:
    """Can all sites in this connected group fit within the penalty budget?

    Pay 1 for a neighboring pair without a link. For a link, pay for every
    step after its second. These costs can only increase as we add sites.
    """
    # Place highly constrained sites first. Each has an earlier neighbor.
    order: list[tuple[int, int]] = []
    root = max(neighbors, key=lambda i: len(neighbors[i]))
    known = {root}
    while known != neighbors.keys():
        i = max(
            neighbors.keys() - known,
            key=lambda v: (len(neighbors[v] & known), len(neighbors[v])),
        )
        contact = neighbors[i] & known
        if not contact:
            raise ValueError("Expected one connected group of sites")
        order.append((i, min(contact)))
        known.add(i)

    placed: dict[int, Point] = {root: (0, 0)}

    def visit(n: int, left: int) -> bool:
        if n == len(order):
            return True
        i, anchor = order[n]
        cx, cy = placed[anchor]
        # The link to the anchor alone would exceed the budget farther out.
        radius = 2 + left
        for x in range(cx - radius, cx + radius + 1):
            dy = radius - abs(x - cx)
            for y in range(cy - dy, cy + dy + 1):
                if n == 0 and not x >= y >= 0:
                    continue  # Rotate or reflect the first link into this sector.
                if (x, y) in placed.values():
                    continue
                cost = 0
                for j, (u, v) in placed.items():
                    d = abs(x - u) + abs(y - v)
                    cost += max(0, d - 2) if j in neighbors[i] else int(d == 1)
                    if cost > left:
                        break
                else:
                    placed[i] = x, y
                    if visit(n + 1, left - cost):
                        return True
                    del placed[i]
        return False

    return visit(0, budget)


class Distance(NamedTuple):
    links: int
    horizontal: int
    vertical: int
    planar_bound: int
    best_square: int
    layouts: int


def compare(mask: Mask) -> Distance:
    """Count each unordered link once. Each pair of layers must be connected."""
    if mask.shape != (64, 64) or np.tril(mask).any():
        raise ValueError("Expected the upper triangle of one stack")
    i, j = np.nonzero(mask)
    x, y, z = np.arange(64) % 4, np.arange(64) // 4 % 4, np.arange(64) // 16
    xy = int((abs(x[i] - x[j]) + abs(y[i] - y[j])).sum())
    depth = int(abs(z[i] - z[j]).sum())

    # At most 112 unit edges on the square lattice. See the counting argument in STUDY_GUIDE.
    n = len(i)
    # Long links and unused adjacent pairs add to this floor. Test the two
    # disjoint pairs of layers separately, even if their sites can interleave.
    lower = 2 * n - 112
    graph = mask | mask.T
    for start in (0, 32):
        group = range(start, start + 32)
        neighbors = {a: {b for b in group if graph[a, b]} for a in group}
        if not can_place(neighbors, 2):
            lower += 3
    lower = max(lower, n)

    # In a 2 x 2 arrangement, each of the four squares occupies a different quarter.
    # Each can rotate and reflect independently. Test all 24 x 8^4 choices.
    tile = np.arange(16, dtype=np.int16).reshape(4, 4)
    orientations = np.array(
        [np.rot90(t, k).ravel() for t in [tile, tile.T] for k in range(4)]
    )
    choices = np.array(list(product(range(8), repeat=4)))
    base = orientations[choices].reshape(-1, 64)
    best: list[int] = []
    count = 0
    for order in permutations(range(4)):
        quarter = np.repeat(np.array(order, dtype=np.int16), 16)
        u = base % 4 + 4 * (quarter % 2)
        v = base // 4 + 4 * (quarter // 2)
        lengths = (abs(u[:, i] - u[:, j]) + abs(v[:, i] - v[:, j])).sum(axis=1)
        best.append(int(lengths.min()))
        count += len(lengths)
    return Distance(n, xy, depth, lower, min(best), count)


if __name__ == "__main__":
    model = trained("cube")[0]
    links = model.links()[0]
    print("All links", compare(model.mask))
    print("Programmed links", compare(model.mask & (links != 0)))
