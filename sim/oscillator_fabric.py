"""Coupled phases in a rotating frame. One time unit is a nominal ring cycle."""

from __future__ import annotations

import math
import random
from dataclasses import dataclass
from collections.abc import Sequence

TWO_PI = 2.0 * math.pi


def wrap_angle(theta: float) -> float:
    """Wrap angle to [-pi, pi)."""
    return (theta + math.pi) % TWO_PI - math.pi


def quadrant_readout(theta: float, theta_ref: float = 0.0) -> int:
    """Round a relative angle to the nearest quarter turn."""
    d = (theta - theta_ref + math.pi / 4.0) % TWO_PI
    return int(d // (math.pi / 2.0)) % 4


def binary_readout(theta: float, theta_ref: float = 0.0) -> int:
    """Sign of the cosine relative to the chosen reference."""
    return 1 if math.cos(theta - theta_ref) >= 0.0 else -1


def xor_phase_detector(theta_i: float, theta_j: float) -> float:
    """Mean agreement of two square waves. The sign of a quarter-turn lag is lost."""
    d = abs(wrap_angle(theta_i - theta_j))
    return 1.0 - 2.0 * (d / math.pi)


def xor_quad_detector(theta_u: float, theta_v: float) -> float:
    """A quarter-turn delay distinguishes lead from lag."""
    return xor_phase_detector(theta_u + 0.5 * math.pi, theta_v)


def rev1_xor_affinity(code: int, theta_u: float, theta_v: float) -> float:
    """Score a model edge by square-wave agreement after its phase shift."""
    table = PROGRAMS["rev1_dna"]
    if type(code) is not int or not 0 <= code < len(table):
        raise ValueError("invalid I/Q edge")
    strength, offset = table[code]
    return strength * xor_phase_detector(theta_u + offset, theta_v) if strength else 0.0


@dataclass
class SiliconParams:
    """Model assumptions. Frequencies and coupling are fractions of the carrier."""
    sigma_mismatch: float = 0.05     # 1-sigma fractional freq mismatch (df / f0)
    k_couple: float = 0.35           # Normalized coupling K / (2*pi*f0)
    k_shil: float = 0.0              # Normalized SHIL strength (0 = continuous)
    shil_harmonic: int = 2           # 2 for binary Ising {0, pi}, 4 for 4-phase
    prc_h2: float = 0.04             # 2nd harmonic PRC distortion (CMOS asymmetry)
    prc_h3: float = 0.14             # 3rd harmonic PRC distortion (diff ring)
    noise_sigma: float = 0.015       # Thermal phase noise per sqrt(cycle)


# Each code selects (signed strength, phase offset in radians).
# Reversing current and shifting phase by pi differ for the second harmonic.
PROGRAMS: dict[str, tuple[tuple[float, float], ...]] = {
    "signed4": ((-1, 0), (-0.5, 0), (0.5, 0), (1, 0)),
    "signed5": ((-1, 0), (-0.5, 0), (0, 0), (0.5, 0), (1, 0)),
    "ternary": ((0, 0), (1, 0), (-1, 0)),
    "phase4": tuple((1, i * math.pi / 2) for i in range(4)),
    "rev1_dna": ((0, 0), (1, 0), (-1, 0), (1, math.pi / 2)),
}


@dataclass(frozen=True)
class Edge:
    u: int
    v: int


@dataclass
class RelaxResult:
    theta: list[float]
    settle_cycles: float | None
    final_max_vel: float | None
    dt_used: float

    @property
    def settled(self) -> bool:
        return self.settle_cycles is not None


class OscillatorFabric:
    def __init__(self, num_osc: int, edges: Sequence[tuple[int, int]], params: SiliconParams,
                 alphabet: str = "signed4", seed: int = 42):
        if num_osc < 1 or alphabet not in PROGRAMS:
            raise ValueError("expected at least one ring and a known alphabet")
        self.n = num_osc
        self.params = params
        self.alphabet = alphabet
        self.rng = random.Random(seed)
        self.df = [self.rng.gauss(0.0, params.sigma_mismatch) for _ in range(num_osc)]
        self.edges = tuple(Edge(u, v) for u, v in edges)
        degree = [0] * num_osc
        for u, v in edges:
            if not (0 <= u < num_osc and 0 <= v < num_osc and u != v):
                raise ValueError(f"invalid edge {(u, v)}")
            degree[u] += 1
            degree[v] += 1
        self.max_degree = max(degree)
        self.set_codes([0] * len(edges))

    def set_codes(self, codes: Sequence[int]) -> None:
        table = PROGRAMS[self.alphabet]
        if len(codes) != len(self.edges) or any(type(c) is not int or not 0 <= c < len(table) for c in codes):
            raise ValueError(f"expected {len(self.edges)} {self.alphabet} codes in 0..{len(table)-1}")
        self._codes = tuple(codes)
        self._active = [(e.u, e.v, *table[c]) for e, c in zip(self.edges, codes, strict=True) if table[c][0]]

    def get_codes(self) -> list[int]:
        return list(self._codes)

    def _compute_rhs(self, th: list[float], shil: float, clamped: dict[int, float],
                     nudges: dict[int, tuple[float, float]]) -> list[float]:
        p = self.params
        velocity = self.df.copy()
        # Every sine harmonic is odd. Each edge pushes its ends equally and oppositely.
        for u, v, strength, offset in self._active:
            d = th[v] - th[u] - offset
            response = math.sin(d)
            if p.prc_h2:
                response += p.prc_h2 * math.sin(2 * d)
            if p.prc_h3:
                response += p.prc_h3 * math.sin(3 * d)
            push = p.k_couple * (strength * response)
            velocity[u] += push
            velocity[v] -= push
        if shil:
            for i, angle in enumerate(th):
                velocity[i] -= shil * math.sin(p.shil_harmonic * angle)
        for i, (target, beta) in nudges.items():
            velocity[i] += beta * math.sin(target - th[i])
        for i in clamped:
            velocity[i] = 0.0
        return velocity

    def stable_dt(self, requested_dt: float) -> float:
        """Conservative step heuristic. Check convergence separately by halving dt."""
        p = self.params
        slope = 1 + 2 * abs(p.prc_h2) + 3 * abs(p.prc_h3)
        rate = self.max_degree * p.k_couple * slope + p.shil_harmonic * p.k_shil
        return min(requested_dt, 0.35 / (TWO_PI * max(1e-6, rate)))

    def relax_detailed(
        self,
        cycles: float = 25.0,
        dt_cycles: float = 0.05,
        clamped: dict[int, float] | None = None,
        nudges: dict[int, tuple[float, float]] | None = None,
        init_theta: Sequence[float] | None = None,
        anneal_shil: bool = False,
        vel_tol: float = 0.02,
        phase_tol_rad: float = 0.08,
        hold_cycles: float = 1.5,
        trace: list[list[float]] | None = None,
        track_settling: bool = True,
    ) -> RelaxResult:
        """Heun integration with additive noise. Optional trace includes time zero.

        A lock must persist through the last step, within both the velocity
        limit and a phase tolerance relative to the final angles.
        """
        clamped = clamped or {}
        nudges = nudges or {}
        p = self.params
        if not all(math.isfinite(x) and x > 0 for x in (cycles, dt_cycles, hold_cycles)):
            raise ValueError("durations must be positive and finite")
        if not all(math.isfinite(x) and x >= 0 for x in (vel_tol, phase_tol_rad, p.noise_sigma,
                                                         p.k_couple, p.k_shil, p.sigma_mismatch)):
            raise ValueError("strengths, spreads and tolerances must be finite and nonnegative")
        if any(not 0 <= k < self.n for k in clamped.keys() | nudges.keys()):
            raise ValueError("invalid ring index")
        th = list(init_theta) if init_theta is not None else [self.rng.uniform(-0.15, 0.15) for _ in self.df]
        values = [*th, *self.df, *clamped.values(), p.prc_h2, p.prc_h3, p.shil_harmonic,
                  *(value for pair in nudges.values() for value in pair)]
        if len(th) != self.n or len(self.df) != self.n or not all(map(math.isfinite, values)):
            raise ValueError("expected one finite phase and frequency per ring and finite drive")
        for idx, val in clamped.items():
            th[idx] = val

        dt = min(cycles, self.stable_dt(dt_cycles))
        steps = round(cycles / dt)
        ramp = max(1, steps // 2)
        scale = TWO_PI * dt
        noise = p.noise_sigma * math.sqrt(dt) * TWO_PI
        history = trace if trace is not None else []
        history.clear()
        velocities: list[float] = []

        def drive(step: int) -> float:
            return p.k_shil * min(1, step / ramp) if anneal_shil else p.k_shil

        for step in range(steps):
            if track_settling or trace is not None:
                history.append(th.copy())
            k1 = self._compute_rhs(th, drive(step), clamped, nudges)
            if track_settling:
                velocities.append(max(map(abs, k1)))
            pred = [clamped[i] if i in clamped else wrap_angle(th[i] + scale * k1[i]) for i in range(self.n)]
            k2 = self._compute_rhs(pred, drive(step + 1), clamped, nudges)
            for i in range(self.n):
                if i not in clamped:
                    jitter = self.rng.gauss(0.0, noise) if noise else 0.0
                    th[i] = wrap_angle(th[i] + 0.5 * scale * (k1[i] + k2[i]) + jitter)
        if not all(map(math.isfinite, th)):
            raise ArithmeticError("nonfinite trajectory")
        if trace is not None:
            trace.append(th.copy())
        if not track_settling:
            return RelaxResult(th, None, None, dt)

        final = max(map(abs, self._compute_rhs(th, p.k_shil, clamped, nudges)))
        tolerance = max(phase_tol_rad, 4 * p.noise_sigma * TWO_PI * math.sqrt(hold_cycles))
        start = steps
        if final <= vel_tol:
            for j in reversed(range(steps)):
                if velocities[j] > vel_tol or any(abs(wrap_angle(a - b)) > tolerance
                                                 for a, b in zip(history[j], th, strict=True)):
                    break
                start = j
        duration = min(cycles, (steps - start) * dt)
        settled_at = start * dt if duration >= hold_cycles else None
        return RelaxResult(th, settled_at, final, dt)


def build_grid_edges(rows: int, cols: int, kings: bool = True) -> list[tuple[int, int]]:
    """Build fixed-degree 2D mesh (4-neighbor or 8-neighbor King's graph)."""
    edges: list[tuple[int, int]] = []
    for r in range(rows):
        for c in range(cols):
            u = r * cols + c
            if c + 1 < cols:
                edges.append((u, r * cols + (c + 1)))
            if r + 1 < rows:
                edges.append((u, (r + 1) * cols + c))
            if kings and r + 1 < rows:
                if c + 1 < cols:
                    edges.append((u, (r + 1) * cols + (c + 1)))
                if c - 1 >= 0:
                    edges.append((u, (r + 1) * cols + (c - 1)))
    return edges


def add_small_world_shortcuts(
    num_osc: int,
    base_edges: Sequence[tuple[int, int]],
    shortcuts_per_node: int = 1,
    seed: int = 123,
) -> list[tuple[int, int]]:
    """Add sparse fixed-degree long-range tile shortcuts to the supplied graph."""
    rng = random.Random(seed)
    edge_set = {(min(u, v), max(u, v)) for (u, v) in base_edges}
    for u in range(num_osc):
        for _ in range(shortcuts_per_node):
            v = rng.randrange(num_osc)
            if v != u:
                e = (min(u, v), max(u, v))
                edge_set.add(e)
    return sorted(edge_set)
