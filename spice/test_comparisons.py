"""Fast checks for the conclusions that do not require a SPICE process."""

import unittest
from collections import Counter
from itertools import pairwise, product

import numpy as np
import triangle as tri
from gap_audit import Rule, digits, events, gaps, patterns, probe
from gap_audit import deck as gap_deck
from learn import corpus
from pair_order import DISTANCE, Trial, alternation, deck, phase, score
from pvt import CORNERS, Corner, energy, rising


class GapTest(unittest.TestCase):
    def test_rule(self) -> None:
        rows = probe()
        lag = gaps(rows)
        wanted = "0001111100"
        for k in range(2):
            answer = Rule(k, 5, 2).predict(lag)
            self.assertEqual(
                "".join(answer.astype(int).astype(str)), "0" * 10 * k + wanted + "0" * 10 * (1 - k)
            )
        # The closer, same-sign pulse takes precedence. Long gaps separate the three rules.
        extra = np.zeros((4, 39), np.int8)
        extra[:, 0] = 1
        extra[0, 3] = 1
        extra[np.arange(4), [5, 8, 10, 16]] = -1
        test = Rule(0, 5, 2)
        self.assertEqual(test.predict(gaps(extra)).tolist(), [False, True, False, True])
        self.assertEqual(test.predict(gaps(extra), "once").tolist(), [False, True, False, False])
        self.assertEqual(test.predict(gaps(extra), "late").tolist(), [False, True, True, True])

    def test_gated_source(self) -> None:
        signals = np.zeros((2, 39), np.int8)
        signals[1, 36] = -1
        circuit = gap_deck("counter", signals, Corner(), 0.09)
        (clk,) = (x for x in circuit.splitlines() if x.startswith("Vclk "))
        self.assertTrue(clk.startswith("Vclk clk 0 PWL(0n 0 160.1n 0 "))
        self.assertEqual(clk.count(" 1.8"), 6)  # leading and trailing high points for three ticks
        self.assertIn("Xcount clk off tap dd 0 counter", circuit)
        self.assertNotIn("Xb clk", circuit)

    def test_counter_states(self) -> None:
        # A full period has ten different future output sequences, one per starting phase.
        window = "0001111100"
        self.assertEqual(len({window[k:] + window[:k] for k in range(10)}), 10)
        # A falling low bit clocks the second bit. Entering four flips the output.
        q0 = q1 = q2 = tap = False
        states = set()
        for k in range(40):
            states.add((q0, q1, q2, tap))
            carry = q0 and q1
            q0, q1, q2, tap = not (q0 or q2), q1 ^ q0, carry, tap ^ carry
            self.assertEqual(int(tap), int(window[k % 10]))
        self.assertEqual(len(states), 10)

    def test_information_lost_before_readout(self) -> None:
        x, labels = corpus()[2]
        pulses = events(x)
        ids = [88, 124, 715]
        np.testing.assert_equal(labels[ids], [2, 5, 9])
        wanted = np.zeros((3, 39), dtype=np.int8)
        wanted[:, [21, 23]] = [-1, 1]
        np.testing.assert_equal(pulses[ids], wanted)
        for values, count, ceiling in ((pulses, 870, 948), (gaps(pulses), 196, 657)):
            grouped: dict[bytes, Counter[int]] = {}
            for code, label in zip(values, labels, strict=True):
                grouped.setdefault(code.tobytes(), Counter())[int(label)] += 1
            self.assertEqual(len(grouped), count)
            self.assertEqual(sum(max(c.values()) for c in grouped.values()), ceiling)

    def test_counts(self) -> None:
        p = patterns()
        counts = np.array([[row[str(i)] for i in range(10)] for row in p], dtype=int)
        self.assertEqual(counts.sum(), 1000)
        self.assertEqual(counts.max(axis=1).sum(), 280)
        self.assertEqual([row["upper_bound"] for row in p], [92, 88, 92, 8])
        all_bits = patterns(tuple(range(10)))
        matrix = np.array([[row[str(i)] for i in range(10)] for row in all_bits], dtype=int)
        active = np.array([str(row["bits"]).count("1") for row in all_bits])
        self.assertEqual(len(all_bits), 60)
        self.assertEqual(matrix.sum(), 1000)
        self.assertEqual(matrix[active == 0].sum(), 198)
        self.assertEqual(matrix[active == 1].sum(), 86)
        self.assertEqual(matrix.max(axis=1).sum(), 547)
        self.assertEqual(sum(int(str(row["correct"])) for row in all_bits), 501)
        np.testing.assert_equal(matrix.sum(axis=0), counts.sum(axis=0))
        r = digits()
        self.assertEqual(len(r), 30)
        self.assertEqual(
            [(s["tp"], s["fp"]) for s in r if s["digit"] in (0, 6)],
            [(100, 85), (99, 60), (100, 129), (94, 75), (94, 58), (95, 96)],
        )
        self.assertEqual(len(set(CORNERS)), 93)


class PairTest(unittest.TestCase):
    def test_edges_must_take_turns(self) -> None:
        a = np.array([0.0, 10.0, 20.0])
        self.assertEqual(alternation(a, a + 4), (True, 4.0))
        self.assertEqual(alternation(a, a), (False, 0.0))
        self.assertEqual(alternation(a, a[:0]), (False, None))
        # Equal counts, but B takes two turns in a row.
        self.assertFalse(alternation(a, np.array([4.0, 6.0, 25.0]))[0])

    def test_turns_logic(self) -> None:
        # Boolean model of turns.spice, assuming separated rising edges and settled logic.
        for length in range(11):
            for order in product((0, 1), repeat=length):
                toggles = [0, 0]
                seen: list[set[int]] = [set(), set()]
                for side in order:
                    seen[side].add(toggles[0] ^ toggles[1])
                    toggles[side] ^= 1
                both_once = len(seen[0]) == len(seen[1]) == 1
                alternating = length >= 2 and all(a != b for a, b in pairwise(order))
                self.assertEqual(both_once, alternating, order)

    def test_phase_tracks_turns(self) -> None:
        a = np.arange(0.0, 400.0, 40.0, dtype=np.float64)
        b = a[1:-1] + 5
        result = phase(a, b)
        assert result is not None
        self.assertEqual(result, (40, 40, 0, 45))
        # Coincident edges every other turn must fail a 1:1 lock even if all levels match.
        skipped = phase(a, b[::2])
        assert skipped is not None
        self.assertGreater(skipped[2], 360)
        self.assertIsNone(phase(a, b[:2]))
        np.testing.assert_allclose(
            rising(np.array([0.0, 2.0, 3.0, 4.0]), np.array([0.0, 2.0, 0.0, 1.0]), 1.0), [1.0, 4.0]
        )

    def test_same_signals(self) -> None:
        trials = [Trial(m) for m in ("both", "ab", "ba", "off", "direct")]
        shared = [
            tuple(
                row
                for row in deck(t).splitlines()
                if row.startswith(("Va a ", "Vb b ", "Vserial ", "Vclk "))
            )
            for t in trials
        ]
        self.assertEqual(len(shared[0]), 4)
        self.assertEqual(len(set(shared)), 1)
        for test, n in zip(trials, [2, 1, 1, 0, 0], strict=True):
            self.assertEqual(deck(test).count("bias vdd vss coupler_plus_1way"), n)

    def test_match_has_identical_inputs_and_timing(self) -> None:
        pair = Trial("both", differences=DISTANCE, task="close")
        direct = pair._replace(circuit="direct")
        self.assertEqual(pair.schedule(), direct.schedule())
        for prefix in ("Va a ", "Vb b ", "Cq ", ".tran "):
            sources = [
                next(line for line in deck(t).splitlines() if line.startswith(prefix))
                for t in (pair, direct)
            ]
            self.assertEqual(*sources)
        self.assertNotIn("serial clk", deck(direct))
        self.assertIn("Xturn sa sb clear q dd 0 turns", deck(pair))

        # The observer must get exactly the same gate signal after changing every input.
        def gate(t: Trial) -> str:
            return next(x for x in deck(t).splitlines() if x.startswith("Vclear "))

        self.assertEqual(gate(pair), gate(pair._replace(differences=(0,) * len(DISTANCE))))

    def test_all_pins_and_truncation(self) -> None:
        # A 2 V source delivers 2 mA and a 1 V source absorbs 1 mA over 2 ns.
        w = np.array([[t, 2, -0.002, 1, 0.001] for t in (0.0, 0.2e-9, 2e-9)])
        np.testing.assert_allclose(energy(w, 1, 2), [0, 0.6, 6.0])
        for bad in (w[:-1], w[:, :-1], w[[0, 1, 1, 2]]):
            with self.assertRaises(ValueError):
                energy(bad, 1, 2)

    def test_locked_can_be_wrong(self) -> None:
        test = Trial("both")
        t = np.arange(0.0, 5001.0, 1.0)
        wave = np.zeros((len(t), 27))
        wave[:, 0] = t * 1e-9
        wave[:, 4] = 1.8 * (t % 40 < 20)
        wave[:, 5] = 1.8 * ((t - 4) % 40 < 20)
        wave[:, 6:8] = wave[:, 4:6] - 0.9
        wave[:, 8] = 0.74
        for start, sign, dv in test.schedule():
            k = (t > start) & (t <= start + 600)
            wave[k, 2:4] = [1.8 * (sign < 0), 1.8 * (sign > 0)]
            wave[k, 15:18:2] = [0.720 + dv / 2000, 0.720 - dv / 2000]
        rows = score(test, wave)
        self.assertTrue(all(r["locked"] for r in rows))
        self.assertEqual(sum(bool(r["correct"]) for r in rows), 4)
        # A stale bit that happens to be right at the deadline is insufficient.
        wave[(t >= 685) & (t <= 700), 1] = 1.8
        first = score(test, wave)[0]
        self.assertTrue(first["correct"])
        self.assertFalse(first["all_reads"])


class TriangleTest(unittest.TestCase):
    def test_identical_external_cues(self) -> None:
        self.assertEqual(len(set(tri.STARTS[:6])), 6)
        self.assertEqual(tri.STARTS[1], (0, 6, 3))
        self.assertEqual(tri.STARTS[-1], (0, 6, 9))
        tests = [tri.deck(tri.Trial(m)).splitlines() for m in tri.CIRCUITS]
        releases = [tuple(x for x in z if x.startswith("Vr")) for z in tests]
        self.assertEqual(len(releases[0]), 3)
        self.assertEqual(len(set(releases)), 1)
        for first, other in zip(*tests[:2], strict=True):
            if first != other:
                self.assertTrue(first.startswith("Venc ") and other.startswith("Venc "))
        self.assertNotEqual(tests[0], tests[1])
        self.assertTrue(all("osc4" not in x for x in tests[-1]))
        for wiring in tri.CIRCUITS:
            # The two independent runs differ in only the reset event on C.
            decks = [tri.deck(tri.Trial(wiring, starts=(cue,))).splitlines() for cue in tri.C_ONLY]
            changed = [a.split()[0] for a, b in zip(*decks, strict=True) if a != b]
            self.assertEqual(changed, ["Vrc"])
            c_pins = [next(x for x in z if x.startswith("Vrc ")) for z in decks]
            self.assertEqual(c_pins[0].split()[3::2], c_pins[1].split()[3::2])

    def test_turn_angles(self) -> None:
        turns = np.arange(0.0, 361.0, 60.0, dtype=np.float64)
        np.testing.assert_equal(tri.gaps(turns, turns + 20), [120.0] * 6)
        np.testing.assert_equal(tri.gaps(turns, turns + 40), [240.0] * 6)
        # Same count and average frequency, but two events in one interval and none in the next.
        bad = turns + 20
        bad[3] = turns[2] + 30
        self.assertEqual(tri.gaps(turns, bad).size, 0)
        self.assertEqual(tri.gaps(turns[:3], turns[:3] + 20).size, 0)

    def test_phase_and_readout_are_independent(self) -> None:
        t = np.arange(0.0, len(tri.STARTS) * tri.SLOT + 1.0)
        wave = np.zeros((len(t), 24))
        wave[:, 0] = t * 1e-9
        for j in range(3):
            lane = wave[:, 1 + 7 * j : 8 + 7 * j]
            lane[:, 0] = 1.8 * ((t - 20 * j) % 60 < 30)
            lane[:, 2] = lane[:, 0]
            lane[:, 3] = 1.8 - lane[:, 0]
            lane[:, 4] = 1.8
            lane[:, 6] = 0.74
        rows = tri.score(tri.Trial("triangle"), wave)
        self.assertEqual([r["direction"] for r in rows], ["ABC"] * 7)
        self.assertEqual([r["expected"] for r in rows], [1, 0, 0, 1, 1, 0, 1])
        self.assertEqual(sum(bool(r["correct"]) for r in rows), 3)
        wave[:, 1] = 0
        silent = tri.score(tri.Trial("triangle"), wave)[0]
        self.assertEqual(silent["direction"], "unresolved")
        self.assertEqual(silent["analog_direction"], "ABC")
        self.assertEqual(silent["cycles"], 0)


if __name__ == "__main__":
    unittest.main()
