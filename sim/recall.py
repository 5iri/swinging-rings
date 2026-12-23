"""Which picture was sent? The same row-major bits drive the model and the circuit."""

import argparse
import math
from collections.abc import Iterator, Sequence
from itertools import combinations

from oscillator_fabric import OscillatorFabric, SiliconParams, binary_readout, build_grid_edges

N = 16
PICTURES = ("1100110011001100", "1111111100000000", "1100110000110011")
WORDS = tuple(int(p, 2) for p in PICTURES)
# The top left is common. Keep three votes each from the bottom left and
# top right and two from the bottom right. Every pair still differs in >=5 bits.
PIXELS = (8, 9, 12, 2, 3, 6, 10, 11)
MASK = sum(1 << (15 - i) for i in PIXELS)
Edge = tuple[int, int]


def graph(shortcut: bool = False) -> list[Edge]:
    # Preserve the SPICE instance order, including for seeded mismatch.
    return sorted(build_grid_edges(4, 4)) + ([(0, 15)] if shortcut else [])


def weights(pictures: Sequence[str], edges: Sequence[Edge], positive_only: bool = False) -> list[int]:
    """Each picture votes for equal or opposite phases. Ties turn the edge off."""
    def vote(i: int, j: int) -> int:
        total = sum(1 if p[i] == p[j] else -1 for p in pictures)
        return int(total > 0) - int(total < 0 and not positive_only)

    return [vote(i, j) for i, j in edges]


def codes(weights: Sequence[int]) -> list[int]:
    return [{0: 0, 1: 1, -1: 2}[w] for w in weights]


def orient(bits: Sequence[int], cue: Sequence[int]) -> list[int]:
    """Resolve one global inversion from the cue. Keep the input orientation on a tie."""
    flip = sum(a != b for a, b in zip(bits, cue, strict=True)) > len(cue) / 2
    return [b ^ flip for b in bits]


def cut(bits: Sequence[int], edges: Sequence[Edge]) -> int:
    return sum(bits[a] != bits[b] for a, b in edges)


def cases(flips: int) -> Iterator[tuple[int, int]]:
    """Yield (answer, observed word) for every fixed-size corruption."""
    for word in WORDS:
        for positions in combinations(range(N), flips):
            yield word, word ^ sum(1 << i for i in positions)


def nearest(cue: int, mask: int = 0xFFFF) -> int | None:
    if not 0 <= cue < 1 << N or not 0 <= mask < 1 << N:
        raise ValueError("expected an unsigned 16-bit cue and mask")
    errors = [((word ^ cue) & mask).bit_count() for word in WORDS]
    best = min(errors)
    return WORDS[errors.index(best)] if errors.count(best) == 1 else None


def minimum_pixels() -> int:
    """Disjoint radius-two balls require five differences between every pair."""
    diffs = [a ^ b for a, b in combinations(WORDS, 2)]
    return min(m.bit_count() for m in range(1 << N)
               if all((d & m).bit_count() >= 5 for d in diffs))


def phase_recall(cue: int, tile: OscillatorFabric) -> int:
    bits = [int(c) for c in f"{cue:016b}"]
    phase = tile.relax_detailed(cycles=22, dt_cycles=0.04, init_theta=[b * math.pi for b in bits],
                                anneal_shil=True, track_settling=False).theta
    result = orient([int(binary_readout(t) < 0) for t in phase], bits)
    return int("".join(map(str, result)), 2)


def split_errors(changed: int) -> bool:
    """Are the flipped bits in different 2×2 squares?"""
    groups = {(i // 8, (i % 4) // 2) for i in range(N) if changed & (1 << i)}
    return len(groups) > 1


def compare_phase(repeats: int) -> None:
    edges = graph()
    params = SiliconParams(k_couple=0.20, k_shil=0.22, sigma_mismatch=0, noise_sigma=0.01)
    for positive_only in (False, True):
        program = codes(weights(PICTURES, edges, positive_only))
        for run in range(repeats):
            correct = [0, 0]
            by_picture = [0] * len(WORDS)
            for index, (target, cue) in enumerate(cases(2)):
                # Match noise between the two programs. Only the cue goes to the model.
                seed = 700 + 1000 * run + index
                tile = OscillatorFabric(N, edges, params, "ternary", seed=seed)
                tile.set_codes(program)
                if phase_recall(cue, tile) == target:
                    correct[split_errors(cue ^ target)] += 1
                    by_picture[WORDS.index(target)] += 1
            print(f"{sum(bool(c) for c in program)} active edges, run {run+1}, "
                  f"{sum(correct)}/360 exact {by_picture}, "
                  f"split {correct[1]}/288, same square {correct[0]}/72", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", type=int, nargs="?", const=1, metavar="REPEATS",
                        help="run 720 paired simulations per repeat (default one)")
    args = parser.parse_args()
    if args.phase is not None and args.phase < 1:
        parser.error("expected at least one repeat")
    print(f"Minimum pixels for up to two errors = {minimum_pixels()} of 16")
    for flips in range(5):
        pairs = list(cases(flips))
        for mask in (0xFFFF, MASK):
            results = [nearest(c, mask) for _, c in pairs]
            exact = sum(a == b for (a, _), b in zip(pairs, results, strict=True))
            print(f"{flips} flips, {mask.bit_count():2} pixels    {exact}/{len(pairs)} exact, "
                  f"{results.count(None)} ties")
    edges = graph()
    program = weights(PICTURES, edges)

    def score(bits: str) -> int:
        return sum(w if bits[i] == bits[j] else -w
                   for (i, j), w in zip(edges, program, strict=True))

    scores = [score(f"{state:016b}") for state in range(1 << N)]
    best = max(scores)
    print("Signed edge scores for vertical, horizontal, quadrants =", list(map(score, PICTURES)))
    print("Best of 65,536 states =", [f"{i:016b}" for i, s in enumerate(scores) if s == best])
    if args.phase:
        compare_phase(args.phase)


if __name__ == "__main__":
    main()
