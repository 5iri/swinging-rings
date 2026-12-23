"""Animate the first trained stack and trace a four-step path on the same digit."""

import argparse
import base64
import json
import math
import subprocess
import sys
from pathlib import Path
from typing import NamedTuple

import numpy as np
from sheet import (
    GRID,
    HERE,
    INK,
    PAPER,
    RUST,
    SOFT,
    TEAL,
    Canvas,
    ink,
    label,
    line,
    page,
)

sys.path.insert(0, str(HERE.parent / "sim"))
from learn import Double, solve

FPS = 24
MOVE = 10 * FPS
SECONDS = 42
ROUTE = (0, 16, 32, 48, 49)


class Film(NamedTuple):
    trace: Double
    angles: Double
    guesses: list[int]
    hops: list[int]
    full: float
    blocked: float
    four: float
    four_blocked: float


def replay(html: Path) -> Film:
    # Read only the numbers embedded in the offline lesson.
    data = {
        r.split()[1]: json.loads(r.split(" = ", 1)[1].rstrip(";"))
        for r in html.read_text().splitlines()
        if r.startswith(("const results = ", "const stackStudy = ", "const shortcut = "))
    }
    model, short = data["stackStudy"], data["shortcut"]
    signal = np.frombuffer(base64.b64decode(data["results"]["samples"]), "<f4")[40:80].astype(float)
    if base64.b64decode(data["results"]["truth"])[1] != 6:
        raise ValueError("The second signal has changed")
    speed = np.array(model["speed"])
    k = np.zeros((len(speed), len(speed)))
    for i, j, weight in model["edges"]:
        k[i, j] = k[j, i] = weight
    q = np.zeros(len(speed))
    q[model["src"]] = signal @ model["encode"] + model["offset"]
    frames = [q]
    for _ in range(MOVE):
        q = solve(q, k / MOVE, speed / MOVE, steps=1)
        frames.append(q)
    angles = np.stack(frames)
    a = angles[:, model["dst"]]
    guesses = (np.c_[np.sin(a), np.cos(a)] @ model["read"] + model["bias"]).argmax(1)
    expected = np.frombuffer(base64.b64decode(model["evolution"]["digit"]), "u1")
    np.testing.assert_array_equal(guesses[:: MOVE // model["n"]], expected[1 :: model["count"]])
    hops = list(base64.b64decode(short["outcomes"]["digit"])[1 :: short["count"]])
    front = model["src"]
    for index, step in enumerate(short["steps"]):
        next_sites = step["dest"]
        link = (front.index(ROUTE[index]), next_sites.index(ROUTE[index + 1]))
        if link not in zip(step["source"], step["target"], strict=True):
            raise ValueError("Missing path in this model")
        front = next_sites
    if hops != [8, 8, 8, 8, 6] or guesses[-1] != 6:
        raise ValueError("Unexpected predictions")
    feedback = model["feedback"]

    def percent(hits: list[int]) -> float:
        return 100 * sum(hits) / (len(hits) * int(model["count"]))

    return Film(
        signal,
        angles,
        guesses.tolist(),
        hops,
        percent(feedback["full"]["hits"]),
        percent(feedback["no_return"]["hits"]),
        percent(short["trained"]),
        percent(short["noReturn"]),
    )


def circle(c: Canvas, x: float, y: float, radius: float, color: str, fill: bool = True) -> None:
    ink(c, color)
    c.arc(x, y, radius, 0, math.tau)
    if fill:
        c.fill()
    else:
        c.set_line_width(3)
        c.stroke()


def opening(s: float, film: Film) -> Canvas:
    c = page(
        "This is a 6",
        "The computer gets 40 heights. Can moving rings carry enough information to recognize the digit?",
    )
    line(c, 142, 495, 1778, 495)
    for j, v in enumerate(film.trace):
        x, y = 180 + j * 40, 495 - 85 * v
        if j <= s * 17:
            if j:
                line(c, x - 40, 495 - 85 * film.trace[j - 1], x, y, TEAL, 5)
            circle(c, x, y, 10, TEAL)
        else:
            circle(c, x, 495, 4, GRID)
    label(
        c, 960, 941, "A learned mix of the heights sets 40 starting angles.", 44, align=0.5, serif=True
    )
    label(
        c, 960, 1012, "Five stacks get eight angles each. Let's follow one stack.", 32, SOFT, align=0.5
    )
    return c


def stack(s: float, film: Film) -> Canvas:
    moving = s < 18
    frame = round(min(10, max(0, s - 6)) * FPS)
    step = max(0, int((s - 18) / 3))
    guess = film.guesses[frame] if moving else film.hops[step]
    if moving:
        c = page(
            "Each ring can change its neighbors' speed",
            "Dots show angles relative to a shared beat. Green rings get the signal. Orange rings read it out.",
        )
    else:
        c = page(
            "What if the rings move in four steps?",
            "Another model learned to use four steps. A message travels one link per step.",
        )
    for layer in range(4):
        x = 144 + layer * 456
        label(c, x + 132, 310, ("Front", "Layer 2", "Layer 3", "Back")[layer], 33, bold=True, align=0.5)
        if not moving and 0 < layer <= step:
            ink(c, TEAL)
            c.set_line_width(5)
            c.move_to(x - 435, 396)
            c.curve_to(x - 358, 318, x - 98, 318, x - 21, 396)
            c.stroke()
            if layer == step:
                # Trace the displayed path, one discrete edge at a time.
                t = min(1.0, (s - 18 - step * 3) / 1.1)
                u = 1 - t
                dx = 435 * u**3 + 3 * 358 * u**2 * t + 3 * 98 * u * t**2 + 21 * t**3
                circle(c, x - dx, 396 - 234 * t * u, 9, TEAL)
        for site in range(16):
            node = layer * 16 + site
            px, py = x + 88 * (site % 4), 420 + 88 * (site // 4)
            left = (site // 4 + site % 4) % 2 == 0
            color = TEAL if layer == 0 and left else RUST if layer == 3 and not left else SOFT
            if moving:
                angle = film.angles[frame, node]
                circle(c, px, py, 28, color, False)
                dx, dy = 28 * math.cos(angle), -28 * math.sin(angle)
                line(c, px, py, px + dx, py + dy, color, 3)
                circle(c, px + dx, py + dy, 8, color)
            else:
                reached = node in ROUTE[: step + 1]
                if step == 4 and node == ROUTE[-1]:
                    line(c, px - 58, py, px - 29, py, TEAL, 5)
                if reached:
                    color = RUST if node == ROUTE[-1] else TEAL
                circle(c, px, py, 31, color if reached or color != SOFT else GRID, reached)
                if node in ROUTE:
                    label(
                        c,
                        px,
                        py + 10,
                        str(node + 1),
                        27,
                        PAPER if reached else SOFT,
                        bold=True,
                        align=0.5,
                    )
    line(c, 80, 786, 1840, 786)
    progress = frame / MOVE if moving else step / 4
    line(c, 80, 786, 80 + 1760 * progress, 786, TEAL, 8)
    status = f"Time     {progress:.0%}" if moving else f"Step     {step} / 4"
    label(c, 80, 887, status, 39, SOFT)
    label(c, 1640, 887, "Guess from all five stacks", 38, align=1)
    label(c, 1790, 910, str(guess), 108, TEAL if guess == 6 else RUST, bold=True, align=0.5)
    message = (
        "Ring 1 starts with part of the signal.",
        "Ring 17 can feel the change after one step.",
        "Ring 33 can feel it after two.",
        "Ring 49 is on the back layer, but it isn't a reader. All 1,000 signals still get an 8.",
        "Now the signal reaches ring 50. This time the guess is right.",
    )
    note = (
        "Every stack reuses the same 64 rings. Watch the guess as the angles change."
        if moving
        else message[step]
    )
    label(c, 80, 1004, note, 38, serif=True)
    return c


def closing(film: Film) -> Canvas:
    c = page(
        "Did the replies matter?",
        "After training, we replaced messages going back toward the front with what a blank stack would send.",
    )
    for x, title in ((1115, "All directions"), (1640, "No replies")):
        label(c, x, 358, title, 38, bold=True, align=0.5)
    for y, title, whole, cut in (
        (493, "Continuous motion", film.full, film.blocked),
        (641, "Four steps", film.four, film.four_blocked),
    ):
        label(c, 120, y, title, 50, serif=True)
        label(c, 1115, y, f"{whole:.2f}%", 55, bold=True, align=0.5)
        label(c, 1380, y, "→", 51, SOFT, align=0.5)
        label(c, 1640, y, f"{cut:.2f}%", 55, RUST if cut < whole else INK, bold=True, align=0.5)
    label(c, 120, 760, "Percent correct on 1,000 test signals, averaged over five runs.", 30, SOFT)
    line(c, 80, 810, 1840, 810)
    label(c, 120, 914, "A reply takes two extra steps. One back, then one forward.", 48, serif=True)
    label(
        c,
        120,
        1004,
        "These are mathematical models. Energy has to be tested separately in a circuit.",
        32,
        SOFT,
    )
    return c


def render(s: float, film: Film) -> Canvas:
    if s < 5:
        return opening(s, film)
    if s < 33:
        return stack(s, film)
    return closing(film)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", nargs="?", type=Path, default=HERE)
    parser.add_argument("--lesson", type=Path, default=HERE.parent / "inference.html")
    args = parser.parse_args()
    film = replay(args.lesson)
    args.folder.mkdir(parents=True, exist_ok=True)
    command = [
        "ffmpeg",
        "-loglevel",
        "error",
        "-y",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "bgr0",
        "-s",
        "1920x1080",
        "-r",
        str(FPS),
        "-i",
        "-",
        "-c:v",
        "libx264",
        "-threads",
        "2",
        "-crf",
        "16",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        str(args.folder / "kuramoto_flow.mp4"),
    ]
    with subprocess.Popen(command, stdin=subprocess.PIPE) as process:
        if process.stdin is None:
            raise RuntimeError("ffmpeg needs a pipe")
        for i in range(SECONDS * FPS):
            image = render(i / FPS, film).get_target()
            process.stdin.write(image.get_data())
        process.stdin.close()
        if process.wait():
            raise RuntimeError("ffmpeg failed")


if __name__ == "__main__":
    main()
