"""Predict each next clean tick from the noisy ticks already received."""

import argparse
import cmath
import json
import math
import random
from collections.abc import Iterator, Sequence
from pathlib import Path
from statistics import fmean, median
from typing import Literal

from oscillator_fabric import wrap_angle

PERIOD = 40.0  # ns
NS = PERIOD / math.tau  # ns per radian
STEP = 32  # first changed interval ends at tick 33
UNIT = math.tau / 65536  # digital state has 8 more fractional bits than the input
Method = Literal["last", "average", "ring", "lag", "rate", "ring+rate"]
METHODS: tuple[Method, ...] = ("last", "average", "ring", "lag", "rate", "ring+rate")
GAINS = (1/32, 1/16, 1/8, 1/4, 1/2, 3/4, 7/8)


def stream(seed: int | None, drift: float) -> tuple[list[float], list[float]]:
    """Offset from reference clock, radians. Tick 64 has no observation."""
    rng = random.Random(seed or 0)
    start = .375 if seed is None else rng.uniform(.25, 1.25)
    clean = [start + drift * max(0, n - STEP) for n in range(2 * STEP + 1)]
    observed = [round((t + (0 if seed is None else rng.gauss(0, .02))) * 256) / 256
                for t in clean[:-1]]
    return [t * math.tau for t in clean], [t * math.tau for t in observed]


def grid(phases: Sequence[float], bins: int) -> list[float]:
    """Round input and output to the nearest time slot, ties to even."""
    if bins < 1 or 65536 % bins:
        raise ValueError("slot count must divide the 16-bit phase scale")
    return [round(round(t / UNIT) / (65536 // bins)) * math.tau / bins for t in phases]


def predict(method: Method, gain: float, observed: Sequence[float], *, extra: int = 0, bits: int = 16) -> list[float]:
    """Result i forecasts tick i+1. Further ticks use the last speed without corrections."""
    if extra < 0:
        raise ValueError("extra ticks cannot be negative")
    if not observed or not all(map(math.isfinite, observed)) or not 0 < gain < 1:
        raise ValueError("need finite observations and gain strictly between zero and one")
    if not 5 <= bits <= 16:
        raise ValueError("state precision must be 5 through 16 bits")
    turn = 1 << bits
    unit = math.tau / turn
    x = observed[0]
    v = cmath.exp(1j * x)
    speed = 0
    out = [x]
    for tick in observed[1:]:
        error = wrap_angle(tick - x)
        position = round(x / unit)
        residual = (round(tick / unit) - position + turn//2) % turn - turn//2
        if method in ("rate", "ring+rate"):
            speed += round(gain * gain / 2 * residual)
        match method:
            case "last":
                x += error
            case "average":
                v = (1 - gain) * v + gain * cmath.exp(1j * tick)
                if abs(v) > 1e-12:
                    x += wrap_angle(cmath.phase(v) - x)
            case "ring" | "ring+rate":
                # Exact one-period solution for a held target. gain = 1 - exp(-2πK).
                x += error - 2 * math.atan2((1 - gain) * math.sin(error / 2), math.cos(error / 2))
                x += speed * unit
            case "lag" | "rate":
                x = (position + round(gain * residual) + speed) * unit
            case _:
                raise ValueError(method)
        out.append(x)
    out.extend(x + n * speed * unit for n in range(1, extra + 1))
    return out


def score(predicted: Sequence[float], targets: Sequence[float]) -> tuple[list[float], int, int | None]:
    """Keep whole turns for slips, even when the two angles look identical."""
    errors = []
    slips = streak = 0
    recovered = previous = None
    for i, (p, t) in enumerate(zip(predicted, targets, strict=True), 1):
        turns = math.floor((p - t + math.pi) / math.tau)
        if previous is not None:
            slips += abs(turns - previous)
        previous = turns
        errors.append(wrap_angle(p - t) * NS)
        if i > STEP and recovered is None:
            streak = streak + 1 if abs(errors[-1]) <= 1 else 0
            if streak == 8:
                recovered = i - STEP
    return errors, slips, recovered


def rmse(errors: Sequence[float]) -> float:
    return math.sqrt(fmean(x * x for x in errors))


def tune(method: Method) -> float:
    """Minimize next-tick RMS error on 32 separate starts, both drift directions."""
    if method == "last":
        return .5  # unused
    training = [stream(seed, d) for seed in range(32) for d in (-.02, .02)]

    def loss(gain: float) -> float:
        return rmse([e for clean, obs in training
                     for e in score(predict(method, gain, obs), clean[1:])[0]])

    return min(GAINS, key=loss)


def trials(start: int, drift: float = .02) -> Iterator[tuple[list[float], list[float]]]:
    for seed in range(start, start + 256):
        for d in (-drift, drift):
            truth, obs = stream(seed, d)
            yield truth[1:], obs


def comparison() -> dict[str, list[float]]:
    """One RMS error per tick. Only the update rule and drift memory vary."""
    curves = {}
    paired: tuple[Method, ...] = ("lag", "ring", "rate", "ring+rate")
    for method in paired:
        runs = [score(predict(method, .5, obs), target)[0] for target, obs in trials(3000)]
        curves[str(method)] = [rmse(column) for column in zip(*runs, strict=True)]
    return curves


def early_and_late(seeds: range, gain: float) -> tuple[float, float]:
    """Score the first eight predictions after tick 32 and the final prediction separately."""
    early, late = [], []
    for seed in seeds:
        for drift in (-.02, 0., .02):
            truth, obs = stream(seed, drift)
            p = grid(predict("rate", gain, grid(obs, 32)), 32)
            errors = score(p, truth[1:])[0]
            early.extend(errors[STEP:STEP+8])
            late.append(errors[-1])
    return rmse(early), rmse(late)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--chart", type=Path, help="save the four curves used by vision.html")
    args = parser.parse_args()
    print("method     gain   steady ns   changed ns   degrees   slips  recovered /512  median ticks")
    for method in METHODS:
        gain = tune(method)
        for drift in (.02, .125):
            steady, changed, recovery = [], [], []
            slips = 0
            for target, obs in trials(1000, drift):
                errors, lost, delay = score(predict(method, gain, obs), target)
                steady.extend(errors[:STEP])
                changed.extend(errors[STEP:])
                slips += lost
                if delay is not None:
                    recovery.append(delay)
            print(f"{method:10} {gain if method != 'last' else '-':5} {rmse(steady):10.4f}"
                  f" {rmse(changed):11.4f} {math.degrees(rmse(changed)/NS):9.3f} {slips:7}"
                  f" {len(recovery):9} {median(recovery) if recovery else '-':11}   ±{drift:.1%}")
    print("slots   rate tracker RMS ns after the change, both input and output rounded")
    for bins in (4, 8, 16, 32, 64, 128, 256):
        changed = []
        for target, obs in trials(2000):
            p = grid(predict("rate", .5, grid(obs, bins)), bins)
            changed.extend(score(p, target)[0][STEP:])
        print(f"{bins:5}   {rmse(changed):.4f}")
    print("matched gain 1/2, RMS ns after the change")
    curves = comparison()
    for name, curve in curves.items():
        print(f"{name:10} {rmse(curve[STEP:]):.5f}")
    if args.chart:
        chart = {key: [round(x, 6) for x in curve] for key, curve in curves.items()}
        args.chart.write_text(f"const curves = {json.dumps(chart)};\n")
    print("32 slots, RMS ns for ticks 33-40 and tick 64, including steady clocks")
    training = {gain: early_and_late(range(32), gain) for gain in GAINS}
    for i in (0, 1):
        best = min(GAINS, key=lambda g: training[g][i])
        early, late = early_and_late(range(4000, 4256), best)
        print(f"gain {best:.2f}  {early:.4f}  {late:.4f}")


if __name__ == "__main__":
    main()
