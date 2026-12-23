"""A plot and the simulator runner must agree, including for broken signals."""

import math
import tempfile
import unittest
from pathlib import Path

from run_sky130 import xor_trace


class TestXorTrace(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name, "wave.txt")

    def record(
        self, signs: tuple[int, ...], end: int = 720, power: bool = True
    ) -> None:
        with self.path.open("w") as f:
            for t in range(0, end + 1):
                wave = math.sin(2 * math.pi * t / 40)
                measurements = [v for s in signs for v in (wave, s * wave)]
                if power:
                    measurements.extend([-1e-5, -2e-5, -3e-5, -4e-5])
                print(*(f"{t}e-9 {y}" for y in measurements), file=f)

    def test_all_inputs(self) -> None:
        self.record((1, -1, -1, 1))
        _, results = xor_trace(self.path)
        self.assertEqual([row.passed for row in results], [True] * 4)
        self.assertEqual([round(row.power or 0) for row in results], [18, 36, 54, 72])
        self.record((1, 1, -1, 1), power=False)
        _, results = xor_trace(self.path)
        self.assertEqual([row.passed for row in results], [True, False, True, True])
        self.assertTrue(all(r.power is None for r in results))

    def test_no_signal(self) -> None:
        self.record((0,) * 4)
        self.assertFalse(any(row.passed for row in xor_trace(self.path)[1]))
        self.path.write_text(
            "".join(" ".join([f"{t}e-9 1.0"] * 8) + "\n" for t in range(720))
        )
        self.assertFalse(any(row.passed for row in xor_trace(self.path)[1]))

    def test_read_failures(self) -> None:
        self.record((1, -1, -1, 1), 640)
        with self.assertRaises(ValueError):
            xor_trace(self.path)
        self.record((1, -1, -1, 1))
        trace = self.path.read_text()
        for bad in (
            trace.replace("501e-9", "500e-9", 1),
            trace.replace("0.0 ", "nan ", 1),
            trace.replace("0e-9 -4e-05", "", 1),
        ):
            self.path.write_text(bad)
            with self.assertRaises(ValueError):
                xor_trace(self.path)


if __name__ == "__main__":
    unittest.main()
