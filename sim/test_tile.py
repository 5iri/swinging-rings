"""Fast checks. Run from the project root with python -m unittest discover -s sim."""

import math
import unittest
from itertools import combinations

from oscillator_fabric import OscillatorFabric, SiliconParams, build_grid_edges, wrap_angle


class Physics(unittest.TestCase):
    def test_pair_has_predicted_gap_or_drifts(self) -> None:
        params = SiliconParams(k_couple=0.1, sigma_mismatch=0, prc_h2=0, prc_h3=0, noise_sigma=0)
        pair = OscillatorFabric(2, [(0, 1)], params, "rev1_dna")
        pair.df = [-0.05, 0.05]
        for code, degrees in [(1, 30), (2, 210), (3, 120), (0, None)]:
            pair.set_codes([code])
            res = pair.relax_detailed(cycles=15, init_theta=[0, 0.2])
            self.assertEqual(res.settled, degrees is not None)
            if degrees is not None:
                self.assertAlmostEqual(wrap_angle(res.theta[1] - res.theta[0] - math.radians(degrees)), 0, places=5)

    def test_invalid_program_never_partially_writes(self) -> None:
        tile = OscillatorFabric(3, [(0, 1), (1, 2)], SiliconParams(), "ternary")
        tile.set_codes([1, 2])
        for codes in [[2], [0, 1, 2], [1, 3], [-1, 4]]:
            with self.subTest(codes=codes), self.assertRaises(ValueError):
                tile.set_codes(codes)
            self.assertEqual(tile.get_codes(), [1, 2])

    def test_time_and_state(self) -> None:
        ring = OscillatorFabric(1, [], SiliconParams(sigma_mismatch=0, noise_sigma=0))
        for cycles in [0, -1, math.inf]:
            with self.assertRaises(ValueError):
                ring.relax_detailed(cycles=cycles)
        with self.assertRaises(ValueError):
            ring.relax_detailed(init_theta=[math.nan])
        self.assertFalse(ring.relax_detailed(cycles=1.49, dt_cycles=0.1).settled)
        self.assertTrue(ring.relax_detailed(cycles=1.5, dt_cycles=0.1).settled)

    def test_same_trajectory_with_or_without_diagnostics(self) -> None:
        trace: list[list[float]] = []
        pair = OscillatorFabric(2, [(0, 1)], SiliconParams(), "phase4")
        pair.set_codes([1])
        initial = pair.rng.getstate()
        result = pair.relax_detailed(cycles=2, trace=trace)
        pair.rng.setstate(initial)
        self.assertEqual(result.theta, pair.relax_detailed(cycles=2, track_settling=False).theta)
        self.assertEqual(result.theta, trace[-1])
        self.assertEqual(len(trace), round(2 / result.dt_used) + 1)

    def test_grid(self) -> None:
        expected = {(i, j) for i, j in combinations(range(16), 2)
                    if max(abs(i // 4 - j // 4), abs(i % 4 - j % 4)) == 1}
        self.assertCountEqual(build_grid_edges(4, 4), expected)


class Recall(unittest.TestCase):
    def test_correctable_radius_and_ties(self) -> None:
        import recall as r

        for flips, count in enumerate([3, 48, 360, 1680]):
            cases = list(r.cases(flips))
            self.assertEqual(len({cue for _, cue in cases}), count)
            for target, cue in cases:
                self.assertEqual(r.nearest(cue), target)
                if flips <= 2:
                    self.assertEqual(r.nearest(cue, r.MASK), target)
        self.assertEqual(sum(r.nearest(cue) is None for _, cue in r.cases(4)), 417)
        self.assertEqual(r.MASK.bit_count(), 8)
        self.assertEqual(r.minimum_pixels(), 8)

    def test_distinct_tasks(self) -> None:
        import recall as r

        edges = r.graph()
        self.assertEqual(len(edges), 42)
        self.assertEqual(sum(r.split_errors(t ^ c) for t, c in r.cases(2)), 288)
        self.assertEqual(r.weights(r.PICTURES, edges, positive_only=True).count(1), 24)
        self.assertEqual(r.weights(r.PICTURES, edges).count(-1), 18)
        self.assertEqual(r.weights(r.PICTURES[:2], edges).count(0), 16)
        self.assertEqual(r.cut(list(map(int, "0101" * 4)), edges), 30)

    def test_polarity_uses_only_the_input(self) -> None:
        import recall as r

        self.assertEqual(r.orient([0, 0, 1], [1, 1, 0]), [1, 1, 0])
        self.assertEqual(r.orient([0, 1], [1, 1]), [0, 1])
