import math
import unittest
from pathlib import Path

from speed import WARMUP, Case, bench, cases, clocks, output_gate, readback, slots
from timing import DRIFTS
from tracker_power import power
from tracking import NS, PERIOD, grid, predict, stream


class SpeedTest(unittest.TestCase):
    def test_only_visible_clock_reaches_the_ring(self) -> None:
        for drift in DRIFTS:
            case = Case(drift=drift)
            ticks, truth = clocks(case)
            self.assertEqual((len(ticks), len(truth)), (64, 8))
            self.assertAlmostEqual(truth[0], WARMUP + 15 + 64 * 40 + 32 * drift * 40)
            self.assertAlmostEqual(truth[-1] - truth[0], 7 * PERIOD * (1 + drift))
            deck = bench(case, ticks, Path("models"), "* test cell")
            drive, = (s for s in deck.splitlines() if s.startswith("Vin "))
            self.assertEqual(len(drive.split("PWL(")[1][:-1].split()), 2 + 8 * 64)
            self.assertTrue(drive.endswith(f"{ticks[-1]+20.25:.8f}n 0)"))
            self.assertNotIn(".ic ", deck)
            self.assertNotIn("uic", deck)
            self.assertNotIn("Itest", deck)
            self.assertNotIn("Vref", deck)
            self.assertEqual(deck, bench(Case(), ticks, Path("models"), "* test cell"))

    def test_gate_waits_for_a_low_clock(self) -> None:
        case = Case()
        ticks, _ = clocks(case)
        library = Path("models")
        rails = " VPWR VPB VGND VNB"
        gate = output_gate(".subckt nor A B Y" + rails, ".subckt both A B X" + rails,
                           ".subckt latch D GATE_N RESET_B Q" + rails)
        plain = bench(case, ticks, library, "* test cell")
        deck = bench(case, ticks, library, "* test cell", gate)
        # The receiver uses the same input, supply and reset, with no external enable.
        self.assertEqual([s for s in deck.splitlines() if s.startswith(("V", "I", "B"))],
                         [s for s in plain.splitlines() if s.startswith(("V", "I", "B"))])
        self.assertIn("Xdut tick ringout rst dd 0 vb hold physical", deck)
        self.assertIn("Xseen rst waiting seen dd dd 0 0 nor", deck)
        self.assertIn("Xwait tick seen waiting dd dd 0 0 nor", deck)
        self.assertIn("Xhold dd ringout seen enable dd dd 0 0 latch", deck)
        self.assertIn("Xbuffer enable ringout q dd dd 0 0 both", deck)
        self.assertEqual(deck.count("Cload q 0 5f"), 1)
        self.assertNotIn("noopiter", deck)
        for case in cases()["mismatch"]:
            mismatch = bench(case, ticks, library, "* test cell", gate)
            self.assertIn(" noopiter", mismatch)
            self.assertNotIn("uic", mismatch.lower())
            self.assertNotIn("noopiter", bench(case, ticks, library, "* test cell"))
        with self.assertRaises(ValueError):
            bench(Case(mode="fixed"), ticks, library, "* test cell", gate)

    def test_ordered_edges_and_power(self) -> None:
        # Last observed rising edge at 49.5. An early glitch inside the gap must count.
        ticks = [9.5, 49.5]

        def trace(outputs: set[int]) -> list[tuple[float, ...]]:
            return [(min(n, 389.5) * 1e-9, 1.8 * (10 <= n < 30 or 50 <= n < 70), 1.8 * (n in outputs),
                     .7, .72, 1.8, -13e-6, 0., 0., 0.) for n in range(391)]

        regular = set(range(90, 371, 40))
        for outputs in (regular, regular | {66, 75}, regular - {130}, set()):
            measured = readback(trace(outputs), ticks, 1.8)
            expected = [n - .5 for n in sorted(outputs) if n >= 71]
            self.assertEqual([round(t, 6) for t in measured.edges], expected)
            self.assertAlmostEqual(measured.active, 23.4)
            self.assertAlmostEqual(measured.silent, 23.4)
            self.assertAlmostEqual(measured.startup_pj, 23.4 * 9.25 / 1000)
            self.assertAlmostEqual(measured.energy_pj(ticks), 23.4 * 389.5 / 1000)
            self.assertEqual([w for w in measured.bad_windows if w >= 0],
                             [i for i in range(8) if sum(69.5+i*40 < e <= 109.5+i*40 for e in expected) != 1])
        rows = trace(regular)
        # A linear ramp from 700 to 732 mV separates the calibration sample from the chart average.
        ramp = [(*r[:3], .7 + (r[0]*1e9 - 69.5)*1e-4, *r[4:]) for r in rows]
        plate = readback(ramp, ticks, 1.8)
        self.assertAlmostEqual(plate.before_mv, 700)
        self.assertAlmostEqual(plate.hold_mv, 716)
        bias = [(*r[:6], -10e-6, 0., 1.4, -2e-6, -1e-6) for r in rows]
        self.assertAlmostEqual(readback(bias, ticks, 1.8).active, 21.5)
        weak = [(*r[:2], r[2]*.65, *r[3:]) for r in rows]
        self.assertEqual(readback(weak, ticks, 1.8).bad_windows, list(range(-1, 8)))
        for bad in (rows[:-2], rows[:10] + rows[30:], rows + rows[-1:], [(*rows[0][:-1], math.nan), *rows[1:]]):
            with self.assertRaises(ValueError):
                readback(bad, ticks, 1.8)

    def test_coverage_and_paired_controls(self) -> None:
        all_cases = [c for group in cases().values() for c in group]
        self.assertEqual(len(set(all_cases)), len(all_cases))
        for c in cases()["noisy"]:
            self.assertIn(Case(c.seed, c.drift, "fixed"), all_cases)
            self.assertIn(Case(c.seed, c.drift), all_cases)
        for c in cases()["fine"]:
            self.assertIn(Case(c.seed, c.drift, c.mode, c.model, c.supply, c.temp), all_cases)
        for c in cases()["charge"]:
            ticks, _ = clocks(c)
            deck = bench(c, ticks, Path("models"), "")
            source, = (s for s in deck.splitlines() if s.startswith("Itest "))
            self.assertTrue(source.startswith(f"Itest 0 hold PWL(0 0 {ticks[-1]+25}n 0"))
        fresh = cases()["fresh"]
        for early, late in zip(fresh[::2], fresh[1::2], strict=True):
            before, missing = clocks(early)
            self.assertEqual(len(before), 41)
            self.assertEqual(before, clocks(late)[0][:41])
            truth, _ = stream(early.seed, early.drift)
            for n, t in enumerate(missing, 41):
                self.assertAlmostEqual(t, WARMUP + n*PERIOD + truth[n]*NS)

    def test_digital_energy_and_weak_output(self) -> None:
        rows = []
        for t in range(2881):
            clk = 1.8 * (16 < t % 40 < 36) + .9 * (t % 40 in (16, 36))
            rows.append((t*1e-9, 1.8, -10e-6, clk, -2e-6, *([0.]*14), 1.8, 0., 1.8, 0., 0.))
        values = power(rows, [5]*72)
        for e in values:
            self.assertAlmostEqual(e, (18 + 1.8)*.04)
        rows[27] = (*rows[27][:-1], .4)
        with self.assertRaises(ValueError):
            power(rows, [5]*72)

    def test_slot_number_is_enough_given_the_next_window(self) -> None:
        for c in cases()["fresh"] + cases()["noisy"][::2]:
            start = clocks(c)[0][-1] + 20
            for gain in (.25, .5):
                for n, t in enumerate(slots(c, gain, 11)):
                    # The cycle boundary comes from the observed pulse, never the clean target.
                    end = start + (n+1)*PERIOD
                    self.assertAlmostEqual(t, end - (end-t % PERIOD) % PERIOD)

    def test_unwrapped_digital_predictions(self) -> None:
        for drift in DRIFTS:
            for seed in (None, 0, 1000, 1005):
                case = Case(seed=seed, drift=drift)
                ticks, truth = clocks(case)
                obs = grid(stream(seed, drift)[1], 32)
                for gain in (.25, .5):
                    forecasts = slots(case, gain)
                    self.assertEqual(len(forecasts), 8)
                    first = grid(predict("rate", gain, obs), 32)[-1]
                    self.assertAlmostEqual(forecasts[0], WARMUP + 64 * PERIOD + first * NS)
                    self.assertTrue(ticks[-1]+20 < forecasts[0] <= ticks[-1]+60)
                    if seed is None and drift == 0:
                        self.assertEqual(forecasts, truth)
