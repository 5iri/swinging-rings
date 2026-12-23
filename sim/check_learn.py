"""Run with NumPy. These tests include a full training run from the published data."""

import unittest

import numpy as np
from arrival import first_arrivals, read_once
from learn import Classifier, Filters, corpus, fit, probabilities, velocity


class TestInference(unittest.TestCase):
    def test_physics(self) -> None:
        rng = np.random.default_rng(26)
        q = rng.uniform(-3, 3, (10, 16)).astype(np.float32)
        k, speed = Classifier("bits").links()
        measured, _ = velocity(q, k, speed)
        sums = (np.sin(q[:, None, :] - q[:, :, None]) * k).sum(2)
        np.testing.assert_allclose(measured, sums, atol=1e-6)
        np.testing.assert_allclose(measured.sum(1), 0, atol=2e-6)
        np.testing.assert_allclose(velocity(q + 1, k, speed)[0], measured, atol=1e-6)

    def test_common_turn(self) -> None:
        rng = np.random.default_rng(21)
        x = rng.normal(size=(6, 40)).astype(np.float32)
        model = Classifier("relative")
        self.assertEqual(model.mask.sum(), 1080)
        pairs = model.gaps
        self.assertIsNotNone(pairs)
        if pairs is None:
            self.fail("The reader needs differences")
        self.assertEqual(pairs.shape, (40, 40))
        self.assertEqual(np.linalg.matrix_rank(pairs), 35)
        for pair in pairs.T:
            a, b = [model.read[i] for i in np.flatnonzero(pair)]
            self.assertTrue(model.mask[a, b])
            self.assertEqual(a // 16, b // 16)
            self.assertEqual(sorted(pair[pair != 0]), [-1, 1])
        before = model.forward(x)[0]
        # Each of the five stacks runs at a different additional speed.
        model.params["speed"] += np.repeat(np.arange(-2, 3), 64)
        np.testing.assert_allclose(model.forward(x)[0], before, atol=2e-6)

    def test_only_neighbors_communicate(self) -> None:
        model = Classifier("stack")
        self.assertEqual(model.mask.sum(), 1080)
        visible = set(model.write)
        for _ in range(4):
            self.assertTrue(visible.isdisjoint(model.read))
            neighbors = (model.mask | model.mask.T)[sorted(visible)].any(0)
            visible.update(map(int, np.flatnonzero(neighbors)))
        self.assertLessEqual(set(model.read), visible)
        x = corpus()[0][0][:10]
        self.assertGreater(float(np.ptp(model.forward(x)[0], axis=0).max()), 0)
        model.params["weight"].fill(0)
        scores, tape = model.forward(x)
        self.assertEqual(float(np.ptp(tape[-1], axis=0).max()), 0)
        # Float32 matrix operations can round equal rows differently across batch sizes.
        self.assertLess(float(np.ptp(scores, axis=0).max()), 1e-6)
        self.assertEqual(len(np.unique(scores.argmax(1))), 1)

    def test_four_updates(self) -> None:
        model = Classifier("four")
        k, speed = (a.astype(np.float64) for a in model.links())
        steps = first_arrivals(k, speed, model.write)
        self.assertEqual(sum(len(s.weight) for s in steps), 720)
        self.assertEqual(steps[-1].dest.tolist(), model.read)
        inputs = np.random.default_rng(14).normal(size=(32, 40))
        exact = np.zeros((32, 320))
        exact[:, model.write] = inputs
        for _ in range(4):
            exact += (
                speed + np.cos(exact) * (np.sin(exact) @ k) - np.sin(exact) * (np.cos(exact) @ k)
            ) / 4
        np.testing.assert_allclose(read_once(steps, inputs), exact[:, model.read], atol=1e-12, rtol=0)

    def test_four_layer_switches(self) -> None:
        model = Classifier("cube")
        self.assertEqual(model.mask.sum(), 216)
        self.assertGreater(len(set(model.table())), 1)
        # With all paths out of the first layer cut, there is one possible reading.
        for site in range(16):
            model.params["weight"][site, site + 16] = 0
        self.assertEqual(len(set(model.table())), 1)

    def test_local_digital_control(self) -> None:
        x = corpus()[1][0][:20]
        for kept, size in ((None, 295), (0, 214), (1, 218), (5, 214), (13, 210)):
            model = Filters(kept=kept)
            width, step = (8, 4) if kept is None else (kept + 1, 1)
            self.assertEqual(sum(w.size for w in model.params.values()), size)
            p = model.params
            views = np.stack([x[:, j : j + width] for j in range(0, 41 - width, step)], axis=1)
            z = np.maximum(views @ p["transform"] + p["delta"], 0)
            expected = z.mean(1) @ p["read"] + p["bias"]
            np.testing.assert_allclose(model.forward(x)[0], expected, atol=1e-6)
            np.testing.assert_array_equal(model.predict(x), expected.argmax(1))
            if kept == 0:
                np.testing.assert_array_equal(model.predict(x), model.predict(np.sort(x, axis=1)))

    def test_windows(self) -> None:
        x = corpus()[0][0][:5]
        model = Classifier("window")
        self.assertEqual(model.mask.sum(), 42)
        p = model.params
        signals = np.stack([x[:, i : i + 8] for i in range(0, 33, 4)], axis=1)
        expected = signals @ p["encode"] + p["offset"]
        scores, (pooled, code, _, _, out) = model.forward(x)
        np.testing.assert_allclose(code.reshape(5, 9, 8), expected, atol=1e-6)
        self.assertEqual(pooled.shape, (5, 16))
        features = np.c_[np.sin(out), np.cos(out)].reshape(5, 9, 16)
        independent = (features @ p["read"] + p["bias"]).mean(1)
        np.testing.assert_allclose(scores, independent, atol=1e-6)
        model.params["weight"].fill(0)
        self.assertLess(float(np.ptp(model.forward(x)[0], axis=0).max()), 1.0e-6)

    def test_sine_filter(self) -> None:
        model = Filters(sine=True)
        x = corpus()[0][0][:7]
        p = model.params
        z = np.stack([x[:, i : i + 8] @ p["transform"] + p["delta"] for i in range(0, 33, 4)], axis=1)
        expected = np.sin(z).mean(1) @ p["read"] + p["bias"]
        np.testing.assert_allclose(model.forward(x)[0], expected, atol=1.0e-6)
        np.testing.assert_array_equal(model.predict(x), expected.argmax(1))

    def test_direction_of_learning(self) -> None:
        model = Classifier("plane")
        x, y = corpus()[0]
        x, y = x[:16], y[:16]
        grad = model.gradient(x, y, *model.forward(x))
        rng = np.random.default_rng(26)
        for key, g in grad.items():
            w = model.params[key]
            old = w.copy()
            delta = rng.normal(size=w.shape).astype(np.float32) * 0.1
            if key == "weight":
                delta *= model.mask
            losses = []
            for direction in (1, -1):
                w[:] = old + direction * 0.002 * delta
                prob = probabilities(model.forward(x)[0])
                losses.append(-float(np.log(prob[np.arange(len(y)), y]).mean()))
            w[:] = old
            numerical = (losses[0] - losses[1]) / 0.004
            self.assertAlmostEqual(numerical, float((g * delta).sum()), delta=0.0003)

    def test_all_addresses(self) -> None:
        train, valid, _ = corpus()
        model = Classifier("bits")
        fit(model, train, valid, 0.03)
        table = np.frombuffer(model.table(), dtype=np.uint8)
        self.assertEqual(len(table), 256)
        # Enter each address on all five passes, without relying on a random digit to cover it.
        desired = np.unpackbits(np.arange(256, dtype=np.uint8)).reshape(256, 8)
        written = np.tile(desired.astype(np.float32) * 2 - 1, (1, 5))
        p = model.params
        p["encode"] = np.eye(40, dtype=np.float32)
        p["offset"].fill(0)
        scores, tape = model.forward(written, steps=80)
        result = np.tile(np.unpackbits(table).reshape(256, 8).astype(np.float32) * 2 - 1, (1, 5))
        np.testing.assert_array_equal(tape[0], result)
        np.testing.assert_array_equal(scores, result @ p["read"] + p["bias"])


if __name__ == "__main__":
    unittest.main()
