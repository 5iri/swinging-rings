import math
import shutil
import subprocess
import tempfile
import unittest
from itertools import pairwise
from pathlib import Path

from pulse_clock import bench, decode, early_late, forecast, interface, measure, metered
from speed import WARMUP, Case, cases, clocks
from speed_report import digital_edges
from tracking import grid, stream


class PulseTest(unittest.TestCase):
    def test_output_resolution_keeps_the_same_estimate(self) -> None:
        self.assertEqual(digital_edges(Case(), 32), clocks(Case())[1])
        for c in cases()["noisy"][::2] + cases()["fresh"]:
            ticks, _ = clocks(c)
            labels = [round((t - WARMUP) / 1.25) % 32 for t in ticks]
            coarse = digital_edges(c, 32)
            fine = digital_edges(c, 1024)
            self.assertEqual([round((t - WARMUP) / 1.25) % 32 for t in coarse], forecast(labels)[-8:])
            self.assertTrue(all(abs(x - y) <= .625 for x, y in zip(coarse, fine, strict=True)))
            # There are no corrections in silence. The internal period stays constant.
            self.assertEqual(len({y - x for x, y in pairwise(fine)}), 1)
        with self.assertRaises(ValueError):
            digital_edges(Case(), 7)

    def test_only_four_sources(self) -> None:
        ticks = clocks(Case())[0]
        for bits in (4, 5):
            slots = 1 << bits
            lines = bench("* placeholder", ticks, 0.125, bits).splitlines()
            sources = [s.split()[0] for s in lines if s.startswith("V")]
            self.assertEqual(sources, ["Vdd", "Vready", "Vmaster", "Vin"])
            master = next(s for s in lines if s.startswith("Vmaster"))
            self.assertTrue(master.endswith(f" {80 / slots:g}n)"))
            gates = interface(bits)
            self.assertEqual(sum("CLK_N" in pins for _, pins in gates), bits - 1)
            # Adding half a turn flips exactly the two high Gray bits, even at the wrap.
            for i in range(slots):
                j = (i + slots // 2) % slots
                self.assertEqual((i ^ i >> 1) ^ (j ^ j >> 1), 3 << (bits - 2))
        with self.assertRaises(ValueError):
            interface(3)

    def test_direction_and_meter_connections(self) -> None:
        # A one-slot correction and a seven-slot correction must get the same vote.
        self.assertEqual(early_late([0, 7]), early_late([0, 1]))
        self.assertEqual(early_late([0, 8]), early_late([0, 15]))
        self.assertEqual(early_late([15, 0])[:2], [15, 0])
        self.assertEqual(early_late([7] * 64), [7] * 71)
        with self.assertRaises(ValueError):
            early_late([16])
        for bits, first_pin in [(4, 9), (5, 14)]:
            controls = f".ends\nX0 dd dd 0\nXio{first_pin-1} dd dd 0\nXio{first_pin} dd dd 0"
            lines = metered(bench(controls, [25.0, 65.0], .125, bits), bits).splitlines()
            self.assertIn("X0 ddmath ddmath 0", lines)
            self.assertIn(f"Xio{first_pin-1} ddtimer ddtimer 0", lines)
            self.assertIn(f"Xio{first_pin} ddpins ddpins 0", lines)
            self.assertIn("wrdata branches.txt i(Vtimer) i(Vmath) i(Vpins)", lines)
            self.assertEqual([s for s in lines if s.startswith("Vin ")],
                             [s for s in bench(controls, [25.0, 65.0], .125, bits).splitlines() if s.startswith("Vin ")])

    def test_raw_pin_measurement(self) -> None:
        # Half-ns output pulses. The gap has eight rising edges. A spurious pulse must fail.
        ticks = [25.0 + 40 * i for i in range(18)]
        ns = 25 + 17 * 40 + 340

        def trace(i: int) -> tuple[float, ...]:
            t = i / 4
            high = t >= 25 and (t - 25) % 40 < 20 and t < ticks[-1] + 20
            update = t >= 45 and (t - 45) % 40 < 1
            q = t >= 65 and (t - 65) % 40 < 0.5
            return (
                t * 1e-9,
                1.8,
                -50e-6,
                .9 if t in ticks else 1.8 * high,
                0.0,
                0.0,
                0.0,
                0.0,
                0.0,
                1.8 * q,
                1.8 * update,
                1.8 * (t < 45),
                1.8 * (t < ticks[-1] + 20),
                *([0.0] * 15),
            )

        rows = [trace(i) for i in range(ns * 4 + 1)]
        out = measure(rows, ticks)
        self.assertEqual(len(out.edges), 8)
        self.assertEqual(out.bad_windows, [])
        self.assertAlmostEqual(out.total_pj, ns * 0.09)
        self.assertEqual(out.predictions, [0] * 25)
        self.assertEqual(measure([r[:-3] for r in rows], ticks), out)
        k = (ns - 8) * 4
        rows[k] = (*rows[k][:9], 1.8, *rows[k][10:])
        faulty = measure(rows, ticks)
        self.assertEqual(faulty.bad_windows, [7])
        self.assertEqual(len(faulty.edges), 9)
        with self.assertRaises(ValueError):
            decode([0.0, 0.8, 1.8])

    @unittest.skipUnless(shutil.which("iverilog") and shutil.which("vvp"), "needs Icarus Verilog")
    def test_slot_tracker(self) -> None:
        for slots in (16, 32):
            with self.subTest(slots=slots):
                self.compare_hardware(slots)

    def compare_hardware(self, slots: int) -> None:
        vectors = []
        for c in cases()["noisy"][::2] + cases()["fresh"]:
            observed = stream(c.seed, c.drift)[1][: c.observations]
            codes = [round(x * slots / math.tau) % slots for x in grid(observed, slots)]
            for i, y in enumerate(early_late(codes) if slots == 16 else forecast(codes)):
                valid = i < len(codes)
                x = codes[i] if valid else i % slots
                vectors.append(f"{int(i == 0)} {int(valid)} {x} {y}\n")
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(__file__).resolve().parents[1] / "sim"
            subprocess.run(
                [
                    "iverilog",
                    "-g2012",
                    "-DEARLY_LATE" if slots == 16 else "-DSLOT",
                    "-s",
                    "test",
                    str(src / "test_tracker.sv"),
                    str(src / ("coarse/tracker.sv" if slots == 16 else "slot_tracker.sv")),
                ],
                cwd=tmp,
                check=True,
            )
            run = subprocess.run(
                ["vvp", "a.out"], cwd=tmp, input="".join(vectors), check=True, capture_output=True, text=True
            )
            self.assertIn(f"{len(vectors)} matched", run.stdout)
