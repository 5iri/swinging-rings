"""Known good and broken four-ring transients, independent of a PDK."""

import tempfile
import unittest
from pathlib import Path

import numpy as np
import verify_mesh2x2_pex as mesh
import verify_target_tile2x2 as target


class LayoutWave(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "wave.dat"
        self.time = np.arange(0, 2500.1, 0.5) * 1e-9
        self.phase = self.time * (2 * np.pi * 20e6)
        self.trace = np.zeros((len(self.time), 14))
        self.trace[:, 0] = self.time
        self.trace[:, -1] = -1e-6

    def read(self, task: str) -> dict[str, object]:
        np.savetxt(self.path, self.trace)
        return target.analyze(self.path, task)

    def group(self, high: tuple[int, ...]) -> None:
        for k in range(4):
            sign = 1 if k in high else -1
            self.trace[:, 1 + 2 * k] = sign * np.sin(self.phase)
            self.trace[:, 2 + 2 * k] = sign * np.cos(self.phase)
            self.trace[:, 9 + k] = 1.8 if k in high else 0

    def test_cut(self) -> None:
        for partner in range(1, 4):
            high = (0, partner)
            self.group(high)
            r = self.read("maxcut")
            self.assertTrue(r["pass_analog"] and r["pass_dff"])
            self.assertEqual(r["best_cut"], 4)
            self.assertEqual(r["groups"], [list(high), sorted(set(range(4)) - set(high))])
        self.group(())
        self.assertFalse(self.read("maxcut")["pass_analog"])
        self.assertTrue(self.read("ferro")["pass_analog"])

    def test_not_a_partition(self) -> None:
        # All six pairs are negatively correlated. No two groups can cut six edges of K4.
        basis = np.stack([np.sin(k * self.phase) for k in (1, 2, 3)], axis=1)
        self.trace[:, 1:9:2] = basis @ np.array([[1, 1, -1, -1], [1, -1, 1, -1], [1, -1, -1, 1]])
        self.assertFalse(self.read("maxcut")["pass_analog"])

    def test_invalid_output(self) -> None:
        self.group((0, 1))
        self.trace[-45, 9] = 0.9
        self.assertFalse(self.read("maxcut")["pass_dff"])

    def test_distinct_solutions(self) -> None:
        self.group((0, 1))
        # The complement is the same partition with the two groups renamed.
        self.trace[self.time < 2200e-9, 9:13] = [0, 0, 1.8, 1.8]
        fixed = self.read("maxcut")
        self.assertTrue(fixed["passed"])
        self.assertEqual(fixed["partitions"], 1)
        self.trace[self.time < 2200e-9, 9:13] = [0, 1.8, 1.8, 0]
        changed = self.read("maxcut")
        self.assertTrue(changed["pass_dff"])
        self.assertEqual(changed["partitions"], 2)
        self.assertFalse(changed["passed"])

    def test_wrong_capture(self) -> None:
        self.group((0, 3))
        self.trace[:, 9:13] = [1.8, 1.8, 0.0, 0.0]
        r = self.read("maxcut")
        self.assertTrue(r["pass_analog"] and r["pass_dff"])
        self.assertFalse(r["passed"])

    def test_earlier_bad_read(self) -> None:
        self.group((0, 1))
        self.trace[3750, 9] = 0
        self.assertFalse(self.read("maxcut")["pass_dff"])

    def test_short_record(self) -> None:
        self.group(())
        self.trace = self.trace[:-300]
        with self.assertRaises(ValueError):
            self.read("ferro")

    def test_irregular_clock(self) -> None:
        # First sample step is 1/100 of the others.
        t = np.insert(np.arange(0, 400, 0.5), 1, 0.005) * 1e-9
        f, _ = mesh.fft_freq(t, np.sin(2 * np.pi * t * 25e6))
        self.assertAlmostEqual(f / 1e6, 25, delta=0.1)


if __name__ == "__main__":
    unittest.main()
