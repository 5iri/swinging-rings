"""Learn which neighbors pull together and which push apart on MNIST-1D.

Run python sim/learn.py for the eight-bit experiment. Use plane or stack for
continuous angles, relative for gaps between neighbors, four for four
discrete updates, or cube for 64 binary rings.
Use memory to measure how many previous heights a filter needs.
For nine overlapping strips of eight, compare window, sine and filters.
"""

from __future__ import annotations

import argparse
import hashlib
import math
import pickletools
from pathlib import Path
from typing import Literal

import numpy as np
from arrival import first_arrivals, read_once
from numpy.typing import NDArray
from recall import graph

Float = NDArray[np.float32]
Double = NDArray[np.float64]
Labels = NDArray[np.int64]
Batch = tuple[Float, Labels]
Weights = dict[str, Float]
Point = tuple[Float, Float, Float]
History = list[tuple[Point, Point | None]]
Tape = tuple[Float, Float, Float, History, Float]
Variant = Literal["bits", "plane", "stack", "relative", "four", "cube", "window"]
# One rate per architecture, chosen across five starts on validation signals.
RATES: dict[Variant, float] = {
    "bits": 0.03,
    "plane": 0.01,
    "stack": 0.03,
    "relative": 0.03,
    "four": 0.03,
    "cube": 0.01,
    "window": 0.035,
}
WRITES = [0, 2, 5, 7, 8, 10, 13, 15]
READS = [i for i in range(16) if i not in WRITES]
SEED = 13
STRENGTH = 0.7
SHA256 = "e95257676e9fb04568e46dda007da22cc8664ccba1451456afde55d7f6dd6aa5"


def corpus() -> tuple[Batch, Batch, Batch]:
    """Only read the four numeric buffers. Never execute a pickle."""
    blob = Path(__file__).with_name("mnist1d").joinpath("mnist1d_data.pkl").read_bytes()
    if hashlib.sha256(blob).hexdigest() != SHA256:
        raise ValueError("Unexpected MNIST-1D data")
    buffers = [
        a for op, a, _ in pickletools.genops(blob) if op.name == "BINBYTES" and isinstance(a, bytes)
    ]
    x, test = [np.frombuffer(b, "<f8").astype(np.float32).reshape(-1, 40) for b in buffers[:2]]
    y, labels = [np.frombuffer(b, "<i8") for b in buffers[2:4]]
    ix = np.random.default_rng(130).permutation(4000)
    a, b = ix[:3200], ix[3200:]
    return (x[a], y[a]), (x[b], y[b]), (test, labels)


def windows(x: Float, width: int = 8, stride: int = 4) -> Float:
    """Stack consecutive views. The 16-ring window slides four places at a time."""
    strips = np.lib.stride_tricks.sliding_window_view(x, width, axis=1)
    return np.asarray(strips[:, ::stride].reshape(-1, width), dtype=np.float32)


def velocity(q: Float, k: Float, speed: Float) -> tuple[Float, Point]:
    """The pull on i is the sum of K[i,j] times sin(q[j] - q[i])."""
    s, c = np.sin(q), np.cos(q)
    u, v = np.matmul(s, k, dtype=q.dtype), np.matmul(c, k, dtype=q.dtype)
    return speed + c * u - s * v, (s, c, s * u + c * v)


def evolve(
    q: Float, k: Float, speed: Float, steps: int, synchronous: bool = False
) -> tuple[Float, History]:
    history: History = []
    if synchronous:
        steps = 4
    dt = 1.0 / steps
    for _ in range(steps):
        start, a = velocity(q, k, speed)
        if synchronous:
            q = q + dt * start
            history.append((a, None))
            continue
        middle, b = velocity(q + (0.5 * dt) * start, k, speed)
        q = q + dt * middle
        history.append((a, b))
    return q, history


def reverse(g: Float, k: Float, history: History) -> tuple[Float, Float, Float]:
    """Follow the loss backward through the same midpoint steps. Each link is reused."""
    dk = np.zeros_like(k)
    dw = np.zeros(len(k), dtype=g.dtype)

    def through_velocity(d: Float, point: Point) -> Float:
        s, c, local = point
        dc, ds = d * c, d * s
        dk[:] += s.T @ dc - c.T @ ds
        dw[:] += d.sum(0)
        return c * (dc @ k.T) + s * (ds @ k.T) - d * local

    dt = 1.0 / len(history)
    for start, middle in reversed(history):
        if middle is None:
            g = g + through_velocity(dt * g, start)
            continue
        back = through_velocity(dt * g, middle)
        g = g + back + through_velocity((0.5 * dt) * back, start)
    return g, dk, dw


def probabilities(scores: Float) -> Float:
    z = np.exp(scores - scores.max(axis=1, keepdims=True))
    return np.asarray(z / z.sum(1, keepdims=True), dtype=scores.dtype)


def error(scores: Float, y: Labels) -> Float:
    d = probabilities(scores)
    d[np.arange(len(y)), y] -= 1
    d /= len(y)
    return d


def signs(y: Float) -> Float:
    return np.asarray(np.where(y >= 0, 1.0, -1.0), dtype=np.float32)


def solve(q: Double, links: Double, speed: Double, steps: int = 80) -> Double:
    """Use fourth-order steps and double precision for decisions near a bit boundary."""

    def slope(a: Double) -> Double:
        z = np.exp(1j * a)
        return np.asarray(speed + (z.conj() * (z @ links)).imag, dtype=np.float64)

    dt = 1 / steps
    for _ in range(steps):
        a = slope(q)
        b = slope(q + 0.5 * dt * a)
        c = slope(q + 0.5 * dt * b)
        d = slope(q + dt * c)
        q = q + (dt / 6) * (a + 2 * b + 2 * c + d)
    return q


def local_gaps() -> Float:
    """Compare adjacent readers on each back layer. Omit the center diagonal to keep eight pairs."""
    edges = [
        (READS.index(a), READS.index(b))
        for a, b in graph()
        if a in READS and b in READS and (a, b) != (6, 9)
    ]
    basis = np.eye(8, dtype=np.float32)
    block = np.stack([basis[b] - basis[a] for a, b in edges], axis=1)
    return np.kron(np.eye(5, dtype=np.float32), block)


class Classifier:
    def __init__(self, variant: Variant, seed: int = SEED) -> None:
        self.seed = seed
        if variant not in RATES:
            raise ValueError("Unknown architecture")
        self.local = variant == "window"
        self.gaps = local_gaps() if variant == "relative" else None
        self.binary = variant in ("bits", "cube")
        self.synchronous = variant == "four"
        levels = 4 if variant in ("stack", "relative", "four", "cube") else 1
        width = 16 * levels
        # A window uses one group. Full signals use five. Binary groups share one program.
        self.sites = width if self.local else 5 * width
        n = width if self.binary else self.sites
        self.write = [j + offset for offset in range(0, self.sites, width) for j in WRITES]
        self.read = [j + offset + width - 16 for offset in range(0, self.sites, width) for j in READS]
        self.mask = np.zeros((n, n), dtype=bool)
        for start in range(0, n, 16):
            for i, j in graph():
                self.mask[start + i, start + j] = True
            if (start + 16) % width:
                sites = start + np.arange(16)
                self.mask[sites, sites + 16] = True

        rng = np.random.default_rng(seed)
        degree = 2 * self.mask.sum() / n
        features = 40 if self.binary else 80
        self.params: Weights = {
            "encode": rng.normal(0, 0.7 / math.sqrt(40), (40, 40)).astype(np.float32),
            "offset": np.zeros(40, dtype=np.float32),
            "read": rng.normal(0, 0.8 / math.sqrt(features), (features, 10)).astype(np.float32),
            "bias": np.zeros(10, dtype=np.float32),
            "weight": (rng.normal(0, 0.9 / math.sqrt(degree), (n, n)) * self.mask).astype(np.float32),
        }
        if not self.binary:
            self.params["speed"] = rng.normal(0, 0.15, n).astype(np.float32)
        if self.local:
            # Keep the same oscillator initialization and replace the global interfaces.
            self.params.update(
                encode=np.random.default_rng(seed + 9).normal(0, 0.25, (8, 8)).astype(np.float32),
                offset=np.zeros(8, dtype=np.float32),
                read=np.random.default_rng(seed).normal(0, 0.5, (16, 10)).astype(np.float32),
            )

    def links(self) -> tuple[Float, Float]:
        k = self.params["weight"]
        if self.binary:
            k = np.float32(STRENGTH) * np.sign(k) * (np.abs(k) >= 0.22)
        return k + k.T, self.params.get("speed", np.zeros(len(k), dtype=np.float32))

    def forward(self, x: Float, steps: int = 10) -> tuple[Float, Tape]:
        p = self.params
        raw = windows(x) if self.local else x
        coded = raw @ p["encode"] + p["offset"]
        k, speed = self.links()
        q = np.zeros((len(coded), self.sites), dtype=x.dtype)
        q[:, self.write] = signs(coded) * (np.pi / 2) if self.binary else coded
        state, history = evolve(q.reshape(-1, len(k)), k, speed, steps, self.synchronous)
        out = state.reshape(q.shape)[:, self.read]
        if self.gaps is not None:
            out = out @ self.gaps
        features = signs(np.sin(out)) if self.binary else np.c_[np.sin(out), np.cos(out)]
        if self.local:
            features = features.reshape(len(x), 9, 16).mean(1)
        return features @ p["read"] + p["bias"], (features, coded, k, history, out)

    def batch(self, x: Float, y: Labels) -> Weights:
        return self.gradient(x, y, *self.forward(x))

    def gradient(self, x: Float, y: Labels, scores: Float, tape: Tape) -> Weights:
        f, z, k, history, out = tape
        d = error(scores, y)
        h = d @ self.params["read"].T
        if self.local:
            h = np.repeat(h / 9, 9, axis=0)
            x = windows(x)
        # Binary switches use smooth slopes during training. Actual predictions use hard bits.
        if self.binary:
            grad = h * np.cos(out) * (1 - np.tanh(np.sin(out)) ** 2)
        else:
            sine, cosine = np.split(h, 2, axis=1)
            grad = sine * np.cos(out) - cosine * np.sin(out)
        delta = np.zeros((len(x), self.sites), dtype=x.dtype)
        delta[:, self.read] = grad if self.gaps is None else grad @ self.gaps.T
        init, weight, speed = reverse(delta.reshape(-1, len(k)), k, history)
        dz = init.reshape(delta.shape)[:, self.write]
        if self.binary:
            dz *= np.pi / 2 * (1 - np.tanh(z) ** 2)
        g = {
            "weight": (weight + weight.T) * self.mask,
            "read": f.T @ d,
            "bias": d.sum(0),
            "encode": x.T @ dz,
            "offset": dz.sum(0),
        }
        if not self.binary:
            g["speed"] = speed
        return g

    def predict(self, x: Float) -> Labels:
        p = self.params
        raw = windows(x) if self.local else x
        z = np.asarray(raw.astype(np.float64) @ p["encode"] + p["offset"], dtype=np.float64)
        if self.binary:
            codes = np.packbits(z >= 0, axis=1)
            values = np.frombuffer(self.table(), dtype=np.uint8)[codes]
            features = 2.0 * np.unpackbits(values, axis=1) - 1.0
        else:
            k, w = (v.astype(np.float64) for v in self.links())
            if self.synchronous:
                stages = first_arrivals(k, w, self.write)
                np.testing.assert_array_equal(stages[-1].dest, self.read)
                out = read_once(stages, z)
            else:
                initial = np.zeros((len(z), self.sites))
                initial[:, self.write] = z
                out = solve(initial, k, w)[:, self.read]
                if self.gaps is not None:
                    out = out @ self.gaps
            features = np.c_[np.sin(out), np.cos(out)]
            if self.local:
                features = features.reshape(len(x), 9, 16).mean(1)
        return np.asarray((features @ p["read"] + p["bias"]).argmax(1), dtype=np.int64)

    def table(self) -> bytes:
        """Every possible output of one fixed, independently reset binary tile."""
        if not self.binary:
            raise ValueError("Continuous angles have no eight-bit address")
        k, speed = self.links()
        bits = np.unpackbits(np.arange(256, dtype=np.uint8)).reshape(256, 8)
        q = np.zeros((256, len(k)))
        q[:, WRITES] = (bits.astype(float) * 2 - 1) * np.pi / 2
        final = solve(q, np.sign(k.astype(float)) * STRENGTH, speed.astype(float))
        return np.packbits(np.sin(final[:, self.read[:8]]) >= 0).tobytes()


class Filters:
    """Average local responses, then choose one of ten digits."""

    def __init__(self, seed: int = SEED, *, sine: bool = False, kept: int | None = None) -> None:
        self.sine = sine
        self.seed = seed
        if kept is None:
            # Match the filters to the 16-ring window's 300 parameters.
            width, stride, count, scale = 8, 4, 15, 0.4
        else:
            # Match 214 parameters. Each filter has width inputs, an offset and ten votes.
            if not 0 <= kept < 40:
                raise ValueError("Keep between 0 and 39 previous heights")
            width, stride = kept + 1, 1
            count = round((214 - 10) / (width + 11))
            scale = 1 / math.sqrt(width)
        self.width, self.stride = width, stride
        self.positions = 1 + (40 - width) // stride
        rng = np.random.default_rng(seed)
        self.params: Weights = {
            "read": rng.normal(0, 0.5, (count, 10)).astype(np.float32),
            "bias": np.zeros(10, dtype=np.float32),
            "transform": rng.normal(0, scale, (width, count)).astype(np.float32),
            "delta": np.zeros(count, dtype=np.float32),
        }

    def forward(self, x: Float) -> tuple[Float, Point]:
        p = self.params
        strips = windows(x, self.width, self.stride)
        inputs = strips @ p["transform"] + p["delta"]
        response = np.sin(inputs) if self.sine else np.maximum(inputs, 0)
        pooled = response.reshape(len(x), self.positions, -1).mean(1)
        return pooled @ p["read"] + p["bias"], (strips, inputs, pooled)

    def batch(self, x: Float, y: Labels) -> Weights:
        scores, (strips, inputs, pooled) = self.forward(x)
        d = error(scores, y)
        slope = np.cos(inputs) if self.sine else (inputs > 0)
        grad = np.repeat((d @ self.params["read"].T) / self.positions, self.positions, axis=0) * slope
        return {
            "read": pooled.T @ d,
            "bias": d.sum(0),
            "transform": strips.T @ grad,
            "delta": grad.sum(0),
        }

    def predict(self, x: Float) -> Labels:
        p = self.params
        inputs = windows(x, self.width, self.stride).astype(float) @ p["transform"] + p["delta"]
        response = np.sin(inputs) if self.sine else np.maximum(inputs, 0)
        pooled = response.reshape(len(x), self.positions, -1).mean(1)
        return np.asarray((pooled @ p["read"] + p["bias"]).argmax(1), dtype=np.int64)


def fit(model: Classifier | Filters, train: Batch, valid: Batch, rate: float) -> int:
    """Optimize by Adam. Choose an epoch by validation hits, then loss."""
    x, y = train
    vx, vy = valid
    m = {k: np.zeros_like(a) for k, a in model.params.items()}
    v = {k: np.zeros_like(a) for k, a in model.params.items()}
    rng = np.random.default_rng(model.seed + 79)
    best = (-1, -math.inf)
    chosen: Weights = {}
    count = when = 0
    for epoch in range(1, 61):
        order = rng.permutation(len(y))
        for start in range(0, len(y), 256):
            i = order[start : start + 256]
            bx = x[i]
            update = model.batch(bx, y[i])
            count += 1
            step = rate * (1 - 0.999**count) ** 0.5 / (1 - 0.9**count)
            for k, a in update.items():
                m[k] = 0.9 * m[k] + 0.1 * a
                v[k] = 0.999 * v[k] + 0.001 * a * a
                model.params[k] -= step * m[k] / (np.sqrt(v[k]) + 1e-8)
            if isinstance(model, Classifier) and model.binary:
                w = model.params["weight"]
                np.clip(w, -0.8, 0.8, out=w)
        scores, _ = model.forward(vx)
        confidence = probabilities(scores)[np.arange(len(vy)), vy]
        key = (
            int((scores.argmax(1) == vy).sum()),
            float(np.log(confidence.clip(1e-30)).mean()),
        )
        if not math.isfinite(key[1]):
            raise ArithmeticError("Nonfinite validation loss")
        if key > best:
            best, when = key, epoch
            chosen = {k: a.copy() for k, a in model.params.items()}
    model.params = chosen
    return when


def trained(mode: Variant) -> tuple[Classifier, int, Batch]:
    train, valid, test = corpus()
    model = Classifier(mode)
    epoch = fit(model, train, valid, RATES[mode])
    return model, epoch, test


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "variant",
        nargs="?",
        default="bits",
        choices=[*RATES, "sine", "filters", "memory"],
    )
    mode = parser.parse_args().variant
    if mode == "memory":
        train, valid, (x, y) = corpus()
        print("Previous heights    Parameters    Correct on 1,000")
        for kept in (0, 1, 5, 13):
            control = Filters(kept=kept)
            fit(control, train, valid, 0.03)
            right = (control.predict(x) == y).sum()
            print(f"{kept:16} {sum(a.size for a in control.params.values()):13} {right:19}")
        return
    if mode in ("filters", "sine"):
        train, valid, (x, y) = corpus()
        control = Filters(sine=mode == "sine")
        epoch = fit(control, train, valid, 0.08)
        print(f"Epoch {epoch}, {sum(w.size for w in control.params.values())} parameters")
        predictions = control.predict(x)
    else:
        model, epoch, (x, y) = trained(mode)
        links = int(model.mask.sum())
        parameters = links + sum(v.size for k, v in model.params.items() if k != "weight")
        print(f"Epoch {epoch}, {parameters} parameters, {links} available links")
        if model.binary:
            k, _ = model.links()
            print(f"{np.count_nonzero(k) // 2} active links")
            print("256-byte lookup SHA-256", hashlib.sha256(model.table()).hexdigest())
        predictions = model.predict(x)
    print(f"Correct on the test set: {int((predictions == y).sum())} / {len(y)}")


if __name__ == "__main__":
    main()
