"""A stable wrong answer and a missing sample must both fail."""
import contextlib
import io
import json
import math
import unittest
from itertools import product
from pathlib import Path

import digital_recall
import recall

import run_tile4x4 as tile


class Readout(unittest.TestCase):
    def test_fixed_votes_and_failure_boundary(self) -> None:
        table = {cue: word for word, cue in digital_recall.pin_table()}
        self.assertEqual(len(table), 256)
        for n, expected in enumerate([3, 48, 360, 1621]):
            self.assertEqual(sum(table[cue & recall.MASK] == word for word, cue in recall.cases(n)), expected)
        self.assertEqual(len({cue & recall.MASK for n in range(3) for _, cue in recall.cases(n)}), 111)

    def test_digital_rejects_wrong_and_incomplete_reads(self) -> None:
        word = recall.WORDS[0]
        rows: list[tile.Row] = [(i * 5e-11, -1e-6, 1.8, 0.0, 0.0) for i in range(401)]
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(digital_recall.check([(word, word)], rows), 0)
            rows[380] = (19e-9, -1e-6, 0.9, 0.0, 0.0)
            self.assertEqual(digital_recall.check([(word, word)], rows), 1)
            with self.assertRaises(ValueError):
                digital_recall.check([(word, word)], rows[:-5])

    def test_saved_circuit_results(self) -> None:
        data = Path(__file__).with_name("recall_runs.js").read_text()
        records = json.loads(data.removeprefix("const trials = ").strip().removesuffix(";"))
        unclocked = {(r["seed"], r["picture"], r["edges"]): r for r in records if "reads" not in r}
        self.assertEqual((len(unclocked), len(records)), (18, 24))
        for r in records:
            target = recall.PICTURES[r["picture"]]
            self.assertEqual(r["target"], target)
            self.assertEqual((int(target, 2) ^ int(r["cue"], 2)).bit_count(), 2)
            self.assertTrue(r["written"] and r["locked"] == 16 and r["pJ"] > 0)
            if "reads" in r:
                base = unclocked[r["seed"], r["picture"], r["edges"]]
                self.assertTrue(r["covered"] and r["reads"])
                self.assertEqual(set(r["reads"]), {base["output"]})
        for edges in [42, 24]:
            self.assertEqual(sum(r["output"] == r["target"] for r in unclocked.values() if r["edges"] == edges), 6)

    def test_third_harmonic_is_not_three_times_the_frequency(self) -> None:
        rows = []
        for i in range(801):
            t = i * 0.5e-9
            phase = 2 * math.pi * 25e6 * t
            rows.append((t, math.sin(phase) + 1.2 * math.sin(3*phase)))
        self.assertAlmostEqual(tile.frequency(rows, 1) or 0.0, 25, places=2)
        self.assertIsNone(tile.frequency([(t, 0.0) for t, _ in rows], 1))

    def test_xor_signed_graph(self) -> None:
        # Test the four active minterms in the archived XOR schematic.
        source = Path(__file__).resolve().parents[1] / "layout/ref_xor_chip_lvs.spice"
        signs = {pins[0]: 1 if pins[1].endswith("_p") else -1
                 for line in source.read_text().splitlines() if line.startswith("Xc_")
                 if (pins := line.split())[5] == "vk_bias"}
        def energy(a: int, b: int, output: int) -> int:
            total = 0
            for h in range(3, 7):
                field = signs[f"Xc_0_{h}"] + a * signs[f"Xc_1_{h}"] + b * signs[f"Xc_2_{h}"]
                total -= abs(field + output * signs[f"Xc_{h}_8_ab"])
            return total
        for a, b in product((1, -1), repeat=2):
            self.assertEqual((energy(a, b, a*b), energy(a, b, -a*b)), (-8, -4))

    def test_clocked(self) -> None:
        for bad, expected in [(None, True), (0.9, False), (1.8, False), (float("nan"), False)]:
            rows = []
            for tick in range(401):
                bit = bad if bad is not None and 112 <= tick <= 115 else 0
                rows.append([(1400 + tick) * 1e-9, *([0] * 18), 1.8 * (10 <= tick % 50 < 35), *([0] * 15), bit])
            sample = tile.tile_clocked.evaluate(rows, [0] * 16, [], "0" * 16, 20)
            self.assertEqual(tile.tile_clocked.accepted(sample, 16), expected)
            self.assertFalse(tile.tile_clocked.accepted(sample, 15))
        empty = tile.tile_clocked.evaluate([], [0] * 16, [], None, 20)
        self.assertFalse(tile.tile_clocked.accepted(empty, 16))

    def test_invalid_waveform(self) -> None:
        for rows in ([], [(0, 1), (2, 1)], [(0, 1), (2, float("nan")), (4, 5)],
                     [(0, 1), (3, 0), (2, 1), (4, 1)], [(0, 0), (1,), (4, 0)]):
            with self.assertRaises(ValueError):
                tile.window(rows, 0, 4)
