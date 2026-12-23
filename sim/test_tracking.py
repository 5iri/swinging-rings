import math
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from oscillator_fabric import OscillatorFabric, SiliconParams, wrap_angle
from tracking import METHODS, NS, STEP, grid, predict, score, stream


class TimingTest(unittest.TestCase):
    def test_constant_and_invalid(self) -> None:
        for method in METHODS:
            predictions = predict(method, 0.5, [math.pi] * 64)
            self.assertEqual(len(predictions), 64)
            for p in predictions:
                self.assertAlmostEqual(wrap_angle(p - math.pi), 0)
            for samples in ([], [math.nan], [1, math.inf]):
                with self.assertRaises(ValueError):
                    predict(method, 0.5, samples)

    def test_no_peeking(self) -> None:
        truth, obs = stream(34, .02)
        back, reverse = stream(34, -.02)
        self.assertEqual(len(truth), len(obs) + 1)
        self.assertEqual(obs[:STEP+1], reverse[:STEP+1])
        self.assertAlmostEqual((truth[STEP+1] - back[STEP+1]) * NS, 1.6)
        for method in METHODS:
            forecasts = predict(method, .25, obs)
            self.assertEqual(forecasts[:STEP+1], predict(method, .25, reverse)[:STEP+1])
            for k in range(1, len(obs)):
                self.assertAlmostEqual(forecasts[k-1], predict(method, .25, obs[:k])[-1])

    def test_turns_and_recovery(self) -> None:
        # Crossing the ±π boundary is harmless. Losing a whole turn is not.
        truth = [3 + .1 * i for i in range(64)]
        aligned = [p + math.tau for p in truth]
        self.assertEqual(score(aligned, truth)[1:], (0, 8))
        slipped = aligned[:34] + truth[34:]
        self.assertEqual(score(slipped, truth)[1], 1)
        self.assertIsNone(score([x + 1 for x in truth], truth)[2])
        with self.assertRaises(ValueError):
            score(truth[:-1], truth)
        for method in METHODS:
            p = predict(method, .5, [wrap_angle(v) for v in truth])
            self.assertEqual(score(p, truth)[1], 0)

    def test_closed_form_matches_fabric(self) -> None:
        ring = OscillatorFabric(1, [], SiliconParams(sigma_mismatch=0, noise_sigma=0))
        for gain in (.125, .5, .875):
            k = -math.log1p(-gain) / math.tau
            for start, target in [(0., .5), (.2, -2.8), (3., -3.), (-3., 2.)]:
                result = ring.relax_detailed(1, .0005, init_theta=[start],
                    nudges={0: (target, k)}, track_settling=False)
                x = predict("ring", gain, [start, target])[-1]
                self.assertAlmostEqual(wrap_angle(x - result.theta[0]), 0, delta=1e-6)

    def test_missing_inputs_preserve_speed(self) -> None:
        for gain in (.5, .25):
            # A second observation 1/8 turn late changes the speed by gain²/16.
            first, *gap = predict("rate", gain, [0, math.tau / 8], extra=7)
            self.assertEqual(first, 0)
            for k, value in enumerate(gap, 1):
                self.assertAlmostEqual(value / math.tau, gain / 8 + k * gain**2 / 16)
            self.assertEqual(len(gap), 8)
        with self.assertRaises(ValueError):
            predict("rate", .5, [0], extra=-1)

    @unittest.skipUnless(shutil.which("iverilog") and shutil.which("vvp"), "needs Icarus Verilog")
    def test_two_register_tracker(self) -> None:
        for shift, bits in ((1, 16), (2, 16), (1, 11), (2, 11)):
            with self.subTest(shift=shift, bits=bits):
                self.verify_streams(shift, bits)

    def verify_streams(self, shift: int, bits: int) -> None:
        vectors = []
        for seed in range(2000, 2256):
            for drift in (-.02, .02):
                samples = grid(stream(seed, drift)[1], 32)
                expected = grid(predict("rate", 2.**-shift, samples, extra=7, bits=bits), 32)
                for n, y in enumerate(expected):
                    valid = n < len(samples)
                    slot = round(samples[n]*32/math.tau) % 32 if valid else (n + seed) % 32
                    vectors.append(f"{int(n == 0)} {int(valid)} {slot} {round(y*32/math.tau)%32}\n")
        with tempfile.TemporaryDirectory() as folder:
            rtl = Path(__file__).resolve().with_name("tracker.sv")
            subprocess.run(["iverilog", "-g2012", f"-Ptest.SHIFT={shift}", f"-Ptest.W={bits}",
                            str(rtl), str(rtl.with_name("test_tracker.sv"))],
                           cwd=folder, check=True)
            run = subprocess.run(["vvp", "a.out"], cwd=folder, input="".join(vectors),
                                 check=True, text=True, capture_output=True)
            self.assertIn(f"{len(vectors)} matched", run.stdout)
