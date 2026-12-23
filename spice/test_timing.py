import json
import unittest
from pathlib import Path
from subprocess import CompletedProcess
from tempfile import TemporaryDirectory
from typing import TextIO
from unittest.mock import patch

from timing import measure, simulate
from tracking import NS, PERIOD, grid, predict, stream


class TimingBenchTest(unittest.TestCase):
    def test_saved_wave_requires_success(self) -> None:
        with TemporaryDirectory() as tmp:
            folder = Path(tmp) / "trial"

            def abort(*args: object, stdout: TextIO, **kwargs: object) -> CompletedProcess[str]:
                (folder / "wave.txt").write_text("0 1\n2e-9 1\n")
                stdout.write("simulation(s) aborted\nngspice-47 done\n")
                return CompletedProcess(["ngspice"], 0)

            with patch("subprocess.run", side_effect=abort) as solver:
                for _ in range(2):
                    with self.assertRaises(RuntimeError):
                        simulate(folder, "small test")
                solver.assert_called_once()
                log = folder / "ngspice.log"
                log.write_text("No. of Data Rows : 2\n")
                with self.assertRaises(RuntimeError):
                    simulate(folder, "small test")
                log.write_text("No. of Data Rows : 2\nngspice-47 done\n")
                self.assertEqual(simulate(folder, "small test"), [(0., 1.), (2e-9, 1.)])
                (folder / "wave.txt").write_text("0 1\n")
                with self.assertRaises(ValueError):
                    simulate(folder, "small test")
                with self.assertRaises(ValueError):
                    simulate(folder, "different circuit")

    def test_first_edge_after_last_pulse(self) -> None:
        # Extra edges at 61 and 92 ns. Ignore the former, flag the latter.
        rows = [(n * 1e-9, 1. if 10 <= n < 30 or 50 <= n < 70 else -1.,
                 1. if n in (61, 80, 92) else -1., -1e-6) for n in range(111)]
        rows[-1] = (109.5e-9, -1., -1., -1e-6)
        ticks = [9.5, 49.5]
        edge, count, power = measure(rows, ticks)
        self.assertAlmostEqual(edge, 79.5)
        self.assertEqual(count, 2)
        self.assertAlmostEqual(power, 1.8)
        for invalid in (rows[:-2], rows[:80] + rows[94:], rows[:50] + rows[70:]):
            with self.assertRaises(ValueError):
                measure(invalid, ticks)

    def test_recorded_missing_ticks(self) -> None:
        data = Path(__file__).with_name("timing_runs.js").read_text()
        runs = json.loads(data.removeprefix("const timing = ").strip().removesuffix(";"))
        self.assertEqual(len(runs), 60)
        for drift in (-.02, 0., .02):
            group = [r for r in runs if r["drift"] == drift and r["mode"] == "on"]
            self.assertCountEqual([r["seed"] for r in group], [None, *range(1000, 1016)])
            for row in group:
                clean, obs = stream(row["seed"], drift)
                target = len(obs)*PERIOD + clean[-1]*NS
                self.assertAlmostEqual(row["target"], target, places=5)
                self.assertEqual(row["edges"], 1)
                self.assertGreater(row["uW"], 0)
                last = (len(obs)-1)*PERIOD + obs[-1]*NS
                self.assertTrue(20 < target + row["circuit"] - last <= 60)
                code = grid(predict("rate", .5, grid(obs, 32)), 32)[-1]
                self.assertAlmostEqual(row["slots"], (code - clean[-1])*NS, places=5)
