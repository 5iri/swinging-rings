"""Can the phase model fit all sixteen two-bit addition examples?"""
from __future__ import annotations

import argparse
import math
import random
import time
from typing import Dict, List, Tuple

from oscillator_fabric import (
    OscillatorFabric,
    SiliconParams,
    binary_readout,
    wrap_angle,
    xor_phase_detector,
)


def make_addition_dataset() -> List[Tuple[int, int, int, List[float], List[float]]]:
    """All 16 pairs (a, b) for a, b in 0..3 -> s = a + b in 0..6."""
    data = []
    for a in range(4):
        for b in range(4):
            s = a + b
            in_bits = [(a >> 1) & 1, a & 1, (b >> 1) & 1, b & 1]
            out_bits = [(s >> 2) & 1, (s >> 1) & 1, s & 1]
            in_ph = [math.pi if bit else 0.0 for bit in in_bits]
            out_ph = [math.pi if bit else 0.0 for bit in out_bits]
            data.append((a, b, s, in_ph, out_ph))
    return data


def build_addition_graph(num_hidden: int, seed: int = 42) -> Tuple[int, List[Tuple[int, int]], int, List[int], List[int]]:
    """
    Layout:
      0: REF (0 deg)
      1..4: Inputs [a1, a0, b1, b0]
      5..5+H-1: Hidden oscillators
      5+H..5+H+2: Output oscillators [s2, s1, s0]
    """
    ref_idx = 0
    in_idxs = [1, 2, 3, 4]
    hid_idxs = list(range(5, 5 + num_hidden))
    out_idxs = [5 + num_hidden, 6 + num_hidden, 7 + num_hidden]
    n = 8 + num_hidden

    edges: List[Tuple[int, int]] = []
    # REF + Inputs -> Hidden
    for u in [ref_idx] + in_idxs:
        for h in hid_idxs:
            edges.append((u, h))
    # Hidden -> Outputs + REF -> Outputs + direct skip Inputs -> Outputs
    for h in hid_idxs:
        for o in out_idxs:
            edges.append((h, o))
    for u in [ref_idx] + in_idxs:
        for o in out_idxs:
            edges.append((u, o))

    return n, edges, ref_idx, in_idxs, out_idxs


def eval_addition(
    fab: OscillatorFabric,
    ref_idx: int,
    in_idxs: List[int],
    out_idxs: List[int],
    dataset: List[Tuple[int, int, int, List[float], List[float]]],
    cycles: float = 12.0,
    dt: float = 0.1,
) -> Tuple[int, int, int]:
    """Returns (exact_sums_out_of_16, exact_bits_out_of_48, pred_for_2_plus_2)."""
    exact_sums = 0
    exact_bits = 0
    pred_2_2 = -1
    neutral = [math.pi / 2.0] * fab.n
    for a, b, s, in_ph, _ in dataset:
        clamped = {ref_idx: 0.0}
        for idx, ph in zip(in_idxs, in_ph, strict=True):
            clamped[idx] = ph
        th = fab.relax_detailed(
            cycles=cycles, dt_cycles=dt, clamped=clamped, init_theta=neutral, anneal_shil=True, track_settling=False
        ).theta
        pred_bits = [0 if binary_readout(th[o], 0.0) == 1 else 1 for o in out_idxs]
        pred_val = (pred_bits[0] << 2) | (pred_bits[1] << 1) | pred_bits[2]
        if a == 2 and b == 2:
            pred_2_2 = pred_val
        if pred_val == s:
            exact_sums += 1
        for pb, tb in zip(pred_bits, [(s >> 2) & 1, (s >> 1) & 1, s & 1], strict=True):
            if pb == tb:
                exact_bits += 1
    return exact_sums, exact_bits, pred_2_2


def train_addition_local_xor(
    num_hidden: int,
    sigma_mismatch: float = 0.05,
    epochs: int = 90,
    seed: int = 42,
    centered: bool = False,
) -> Dict[str, int]:
    dataset = make_addition_dataset()
    n, edges, ref_idx, in_idxs, out_idxs = build_addition_graph(num_hidden, seed=seed)

    # Scale coupling gently with fan-in so local phase torque stays well-conditioned!
    k_eff = min(0.35, 2.2 / max(6, num_hidden + 5))
    params = SiliconParams(
        sigma_mismatch=sigma_mismatch,
        k_couple=k_eff,
        k_shil=0.20,
        shil_harmonic=2,
        prc_h2=0.04,
        prc_h3=0.14,
        noise_sigma=0.01,
    )
    fab = OscillatorFabric(n, edges, params, alphabet="ternary", seed=seed)
    rng = random.Random(seed + 99)
    num_edges = len(edges)

    # Per-synapse local accumulator (analog cap / 4-bit Delta-Sigma counter)
    # Quantized to 2-bit DNA ternary {-1, 0, +1}
    acc = [rng.uniform(-0.8, 0.8) for _ in range(num_edges)]

    def quantize(v: float) -> int:
        if v > 0.28:
            return 1   # +K
        elif v < -0.28:
            return 2   # -K
        return 0       # OFF

    neutral = [math.pi / 2.0] * n
    best_sums = -1
    best_bits = -1
    best_codes = [quantize(v) for v in acc]
    fab.set_codes(best_codes)
    init_sums, init_bits, init_2_2 = eval_addition(fab, ref_idx, in_idxs, out_idxs, dataset)

    beta = 0.65 if centered else 0.9
    lr = 0.65 if centered else 0.85
    saved_shil = fab.params.k_shil

    for ep in range(epochs):
        codes = [quantize(v) for v in acc]
        fab.set_codes(codes)
        grad = [0.0] * num_edges

        # In Centered EqProp mode, disable 2f0 SHIL during learning so hidden phases
        # carry smooth analog gradients instead of freezing in binary 0/180 wells.
        if centered:
            fab.params.k_shil = 0.0

        # Mini-epoch over all 16 addition examples
        for _, _, _, in_ph, out_ph in dataset:
            clamped = {ref_idx: 0.0}
            for idx, ph in zip(in_idxs, in_ph, strict=True):
                clamped[idx] = ph

            # 1. Free relaxation
            th_f = fab.relax_detailed(
                cycles=8.0,
                dt_cycles=0.10,
                clamped=clamped,
                init_theta=neutral,
                anneal_shil=(not centered),
                track_settling=False,
            ).theta
            # 2. Positive nudge (+beta toward target)
            nudges_p = {o: (tgt_ph, beta) for o, tgt_ph in zip(out_idxs, out_ph, strict=True)}
            th_p = fab.relax_detailed(
                cycles=5.5,
                dt_cycles=0.10,
                clamped=clamped,
                nudges=nudges_p,
                init_theta=th_f,
                anneal_shil=False,
                track_settling=False,
            ).theta
            if centered:
                # 3. Negative nudge (-beta away from target, eliminating O(beta) bias)
                nudges_m = {o: (wrap_angle(tgt_ph + math.pi), beta) for o, tgt_ph in zip(out_idxs, out_ph, strict=True)}
                th_m = fab.relax_detailed(
                    cycles=5.5,
                    dt_cycles=0.10,
                    clamped=clamped,
                    nudges=nudges_m,
                    init_theta=th_f,
                    anneal_shil=False,
                    track_settling=False,
                ).theta
            else:
                th_m = th_f

            # Local 1-gate XOR phase detector difference on every edge in parallel!
            for eidx, e in enumerate(fab.edges):
                grad[eidx] += xor_phase_detector(th_p[e.u], th_p[e.v]) - xor_phase_detector(th_m[e.u], th_m[e.v])

        fab.params.k_shil = saved_shil

        # Apply local accumulator updates
        for eidx in range(num_edges):
            acc[eidx] = max(-1.6, min(1.6, acc[eidx] + lr * (grad[eidx] / 16.0)))

        if (ep + 1) % 10 == 0 or ep == epochs - 1:
            fab.set_codes([quantize(v) for v in acc])
            es, eb, p22 = eval_addition(fab, ref_idx, in_idxs, out_idxs, dataset)
            if (es, eb) > (best_sums, best_bits):
                best_sums, best_bits = es, eb
                best_codes = [quantize(v) for v in acc]
            if best_sums == 16:
                break

    fab.params.k_shil = saved_shil
    fab.set_codes(best_codes)
    final_sums, final_bits, final_2_2 = eval_addition(fab, ref_idx, in_idxs, out_idxs, dataset, cycles=16.0, dt=0.08)
    return {
        "n_osc": n,
        "num_hidden": num_hidden,
        "num_edges": num_edges,
        "init_sums": init_sums,
        "init_2_2": init_2_2,
        "final_sums": final_sums,
        "final_bits": final_bits,
        "final_2_2": final_2_2,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Emergent 2-bit addition via Local XOR EqProp")
    parser.add_argument(
        "--mode",
        choices=["legacy", "centered", "both"],
        default="both",
        help="legacy = 1-sided SHIL-on; centered = +beta/-beta SHIL-off during learning",
    )
    parser.add_argument("--epochs", type=int, default=80)
    args = parser.parse_args()

    t0 = time.time()
    modes = ["legacy", "centered"] if args.mode == "both" else [args.mode]
    for mode in modes:
        centered = mode == "centered"
        print("=" * 84, flush=True)
        print(f"Addition model, best of two seeds [{mode.upper()}]: 2-bit + 2-bit Addition (0..3 + 0..3)", flush=True)
        print("  Assumed frequency mismatch = 5%", flush=True)
        desc = "Centered (+beta/-beta, SHIL OFF in learning)" if centered else "1-Sided (0/+beta, SHIL ON)"
        print(f"  Synapses: 2-Bit DNA Ternary {{-1, 0, +1}}  |  Learning: {desc}", flush=True)
        print("=" * 84, flush=True)
        print(
            f"{'Hidden H':>9} | {'Total N':>7} | {'Synapses':>8} | {'Before':>9} | "
            f"{'After Sums':>12} | {'Bit Acc':>9} | {'2 + 2 = ?':>10}",
            flush=True,
        )
        print("-" * 84, flush=True)

        for h in [2, 6, 12, 20]:
            best_res = None
            for sd in [42, 77]:
                res = train_addition_local_xor(
                    num_hidden=h, sigma_mismatch=0.05, epochs=args.epochs, seed=sd, centered=centered
                )
                if best_res is None or (res["final_sums"], res["final_bits"]) > (
                    best_res["final_sums"],
                    best_res["final_bits"],
                ):
                    best_res = res
            assert best_res is not None
            ok_mark = "4 ✓" if best_res["final_2_2"] == 4 else f"{best_res['final_2_2']} ✗"
            print(
                f"{best_res['num_hidden']:9d} | {best_res['n_osc']:7d} | {best_res['num_edges']:8d} | "
                f"{best_res['init_sums']:2d}/16     | {best_res['final_sums']:2d}/16 ({100*best_res['final_sums']/16:5.1f}%) | "
                f"{100*best_res['final_bits']/48:8.1f}% | {ok_mark:>10}",
                flush=True,
            )
    print(f"\nCompleted in {time.time() - t0:.1f}s.", flush=True)


if __name__ == "__main__":
    main()
