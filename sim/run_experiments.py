"""Exploratory phase experiments. Read exact recall and settling separately."""
from __future__ import annotations

import math
import random
import statistics
import time
from typing import Dict, List, Tuple

import recall
from oscillator_fabric import (
    PROGRAMS,
    OscillatorFabric,
    SiliconParams,
    add_small_world_shortcuts,
    binary_readout,
    build_grid_edges,
    xor_phase_detector,
)


# ---------------------------------------------------------------------------
# Experiment 1: 3x3 (9-Oscillator) Associative Pattern Restoration vs Mismatch
# ---------------------------------------------------------------------------
def run_experiment_1_associative_memory() -> None:
    print("=" * 80, flush=True)
    print("EXPERIMENT 1: 3x3 (9-Osc) Associative Memory under assumed mismatch and harmonics", flush=True)
    print("  Topology: 3x3 King's graph (20 edges), 2-bit ternary {-1,0,+1}", flush=True)
    print("  Readout uses the sign of the cosine. Either global polarity counts.", flush=True)
    print("=" * 80, flush=True)

    edges = build_grid_edges(3, 3, kings=True)
    # Two near-orthogonal 3x3 visual patterns (vertical stripes vs horizontal stripes)
    pat_a = [
        +1, -1, +1,
        +1, -1, +1,
        +1, -1, +1,
    ]
    pat_b = [
        +1, +1, +1,
        -1, -1, -1,
        +1, +1, +1,
    ]

    pictures = ["".join("1" if b > 0 else "0" for b in pat) for pat in (pat_a, pat_b)]
    codes_ternary = recall.codes(recall.weights(pictures, edges))

    print(
        f"{'Mismatch (1σ)':>14} | {'K/σ Ratio':>10} | {'Ideal Sine':>12} | "
        f"{'CMOS PRC (h3=.14)':>18} | {'Lock Time (cyc)':>16}",
        flush=True,
    )
    print("-" * 80, flush=True)

    for sigma in [0.00, 0.02, 0.05, 0.08, 0.10, 0.15, 0.20]:
        accs = {}
        settles = []
        for mode_name, h2, h3 in [("ideal", 0.0, 0.0), ("cmos", 0.04, 0.14)]:
            correct = 0
            total = 0
            for die_seed in range(25):
                params = SiliconParams(
                    sigma_mismatch=sigma,
                    k_couple=0.35,
                    k_shil=0.22,
                    shil_harmonic=2,
                    prc_h2=h2,
                    prc_h3=h3,
                    noise_sigma=0.012,
                )
                fab = OscillatorFabric(9, edges, params, alphabet="ternary", seed=100 + die_seed)
                fab.set_codes(codes_ternary)
                for pat in (pat_a, pat_b):
                    rng = random.Random(die_seed * 17 + (1 if pat is pat_a else 2))
                    corrupt_idxs = set(rng.sample(range(9), 2))  # 22% bit corruption
                    init_th = [
                        (math.pi if pat[i] == -1 else 0.0)
                        + (math.pi if i in corrupt_idxs else 0.0)
                        + rng.uniform(-0.25, 0.25)
                        for i in range(9)
                    ]
                    result = fab.relax_detailed(cycles=22.0, dt_cycles=0.06, init_theta=init_th, anneal_shil=True)
                    if mode_name == "cmos" and result.settle_cycles is not None:
                        settles.append(result.settle_cycles)
                    pred = [binary_readout(t, 0.0) for t in result.theta]
                    # Global inversion is immaterial for this historical score.
                    if pred == pat or pred == [-bit for bit in pat]:
                        correct += 1
                    total += 1
            accs[mode_name] = 100.0 * correct / total
        time_text = f"{statistics.mean(settles):.2f}c" if settles else "—"
        ratio_str = "inf" if sigma == 0 else f"{0.35 / sigma:6.1f}x"
        print(
            f"{sigma*100:13.1f}% | {ratio_str:>10} | {accs['ideal']:11.1f}% | "
            f"{accs['cmos']:17.1f}% | {time_text:>9} ({len(settles)}/{total})",
            flush=True,
        )


# ---------------------------------------------------------------------------
# Experiment 2: Non-Linear XOR Learning on 9-Osc Tile (Local EqProp vs DNA ES)
# ---------------------------------------------------------------------------
def build_rev1_compute_graph() -> Tuple[int, List[Tuple[int, int]], int, List[int], int]:
    """
    Rev 1 (2x2 Tiny Tapeout) 9-Oscillator Fixed-Degree Tile:
      osc 0: Reference phase oscillator (clamped to 0 deg)
      osc 1, 2: Input oscillators (clamped to {0, pi} via 0-DAC digital mux)
      osc 3, 4, 5, 6, 7: 5 Hidden oscillators
      osc 8: Output oscillator (0-ADC 1-bit flip-flop readout vs osc 0)
    Every oscillator has bounded degree <= 6 (scalable fixed-degree tile).
    """
    edges = [
        # Ref + Inputs -> Hidden layer
        (0, 3), (0, 4), (0, 5), (0, 6), (0, 7),
        (1, 3), (1, 4), (1, 5), (1, 6), (1, 7),
        (2, 3), (2, 4), (2, 5), (2, 6), (2, 7),
        # Hidden + Ref -> Output
        (3, 8), (4, 8), (5, 8), (6, 8), (7, 8), (0, 8),
    ]
    return 9, edges, 0, [1, 2], 8


XOR_DATASET = [
    ((0.0, 0.0), 0.0),          # (0, 0) -> 0 deg (+1)
    ((0.0, math.pi), math.pi),  # (0, 1) -> 180 deg (-1)
    ((math.pi, 0.0), math.pi),  # (1, 0) -> 180 deg (-1)
    ((math.pi, math.pi), 0.0),  # (1, 1) -> 0 deg (+1)
]


def evaluate_xor(
    fab: OscillatorFabric,
    ref_idx: int,
    in_idxs: List[int],
    out_idx: int,
    cycles: float = 16.0,
    dt_cycles: float = 0.08,
) -> Tuple[float, float]:
    """Return (accuracy, mean_cosine_alignment) on XOR using pi/2 quadrature reset & 0-ADC readout."""
    correct = 0
    align_sum = 0.0
    # Start halfway between binary states to avoid the sine zero at pi.
    neutral_init = [math.pi / 2.0] * fab.n
    for (p1, p2), target in XOR_DATASET:
        clamped = {ref_idx: 0.0, in_idxs[0]: p1, in_idxs[1]: p2}
        th = fab.relax_detailed(cycles=cycles, dt_cycles=dt_cycles, clamped=clamped, init_theta=neutral_init, anneal_shil=True, track_settling=False).theta
        pred_bit = binary_readout(th[out_idx], 0.0)
        tgt_bit = 1 if target == 0.0 else -1
        if pred_bit == tgt_bit:
            correct += 1
        align_sum += math.cos(th[out_idx] - target)
    return correct / 4.0, align_sum / 4.0


def train_local_xor_eqprop(
    fab: OscillatorFabric,
    ref_idx: int,
    in_idxs: List[int],
    out_idx: int,
    epochs: int = 80,
    beta: float = 0.7,
    lr: float = 0.6,
) -> Tuple[List[int], int]:
    """
    Physical Local XOR Contrastive Learning (EqProp) updating 2-bit DNA latches
    via per-synapse local accumulator (Tiki-Taka / Delta-Sigma discrete update).
    """
    num_edges = len(fab.edges)
    rng = random.Random(fab.rng.randrange(10**9))
    acc = [rng.uniform(-1.0, 1.0) for _ in range(num_edges)]

    def quantize_to_code(val: float) -> int:
        if fab.alphabet == "signed4":
            if val < -0.9:
                return 0   # -2
            elif val < 0.0:
                return 1   # -1
            elif val < 0.9:
                return 2   # +1
            else:
                return 3   # +2
        elif fab.alphabet == "ternary":
            if val > 0.30:
                return 1   # +1
            elif val < -0.30:
                return 2   # -1
            else:
                return 0   # 0 (OFF)
        return 0

    neutral_init = [math.pi / 2.0] * fab.n
    best_score = -1e9
    best_codes = [quantize_to_code(a) for a in acc]
    solved_epoch = -1

    for ep in range(epochs):
        codes = [quantize_to_code(a) for a in acc]
        fab.set_codes(codes)
        grad_sum = [0.0] * num_edges
        correct = 0
        align = 0.0

        for (p1, p2), target in XOR_DATASET:
            clamped = {ref_idx: 0.0, in_idxs[0]: p1, in_idxs[1]: p2}
            # Free and nudged trajectories share the same inputs.
            th_free = fab.relax_detailed(cycles=12.0, dt_cycles=0.1, clamped=clamped, init_theta=neutral_init, anneal_shil=True, track_settling=False).theta
            pred_bit = binary_readout(th_free[out_idx], 0.0)
            tgt_bit = 1 if target == 0.0 else -1
            if pred_bit == tgt_bit:
                correct += 1
            align += math.cos(th_free[out_idx] - target)

            th_nudge = fab.relax_detailed(
                cycles=8.0,
                dt_cycles=0.1,
                clamped=clamped,
                nudges={out_idx: (target, beta)},
                init_theta=th_free,
                anneal_shil=False, track_settling=False,
            ).theta

            for idx, e in enumerate(fab.edges):
                c_free = xor_phase_detector(th_free[e.u], th_free[e.v])
                c_nudge = xor_phase_detector(th_nudge[e.u], th_nudge[e.v])
                grad_sum[idx] += (c_nudge - c_free)

        score = (correct / 4.0) * 2.0 + (align / 4.0)
        if score > best_score:
            best_score = score
            best_codes = list(codes)

        if correct == 4:
            eval_acc, eval_al = evaluate_xor(fab, ref_idx, in_idxs, out_idx)
            if eval_acc == 1.0 and eval_al > 0.7:
                solved_epoch = ep + 1
                best_codes = list(codes)
                break

        for idx in range(num_edges):
            acc[idx] = max(-1.8, min(1.8, acc[idx] + lr * (grad_sum[idx] / 4.0)))

    fab.set_codes(best_codes)
    return best_codes, solved_epoch


def train_dna_mutation(
    fab: OscillatorFabric,
    ref_idx: int,
    in_idxs: List[int],
    out_idx: int,
    generations: int = 80,
    pop_size: int = 6,
    cycles: float = 12.0,
    dt_cycles: float = 0.1,
) -> Tuple[List[int], int]:
    """DNA-Style 2-Bit Discrete Mutation & Selection (Zero ADCs, Zero DACs, Zero Gradients)."""
    rng = random.Random(fab.rng.randrange(10**9))
    num_edges = len(fab.edges)
    num_states = len(PROGRAMS[fab.alphabet])

    genome = [rng.randrange(num_states) for _ in range(num_edges)]
    fab.set_codes(genome)
    best_acc, best_fit = evaluate_xor(fab, ref_idx, in_idxs, out_idx, cycles=cycles, dt_cycles=dt_cycles)
    solved_gen = -1

    for gen in range(generations):
        if best_acc == 1.0 and best_fit > 0.80:
            solved_gen = gen + 1
            break
        candidates = []
        for _ in range(pop_size):
            child = list(genome)
            n_mut = rng.choice([1, 1, 2, 3])
            for m_idx in rng.sample(range(num_edges), n_mut):
                child[m_idx] = rng.randrange(num_states)
            fab.set_codes(child)
            acc, fit = evaluate_xor(fab, ref_idx, in_idxs, out_idx, cycles=cycles, dt_cycles=dt_cycles)
            candidates.append((acc * 2.0 + fit, acc, fit, child))

        candidates.sort(key=lambda x: x[0], reverse=True)
        top_score, top_acc, top_fit, top_child = candidates[0]
        if top_score >= (best_acc * 2.0 + best_fit):
            genome = top_child
            best_acc, best_fit = top_acc, top_fit
            if best_acc == 1.0 and solved_gen == -1:
                solved_gen = gen + 1

    fab.set_codes(genome)
    return genome, solved_gen


def run_experiment_2_in_situ_learning() -> None:
    print("\n" + "=" * 80, flush=True)
    print("EXPERIMENT 2: Non-Linear XOR on Rev 1 (9-Osc) Tile under assumed frequency mismatch", flush=True)
    print("  Hidden nodes start halfway between binary states.", flush=True)
    print("  Comparing: Offline-Ideal Deploy vs Local XOR EqProp vs DNA 2-Bit Mutation", flush=True)
    print("=" * 80, flush=True)

    n, edges, ref_idx, in_idxs, out_idx = build_rev1_compute_graph()

    # Train golden offline 2-bit genomes on an IDEAL die (0% mismatch) for each alphabet
    golden: Dict[str, List[int]] = {}
    for alph in ["ternary", "signed4", "phase4"]:
        ideal_params = SiliconParams(
            sigma_mismatch=0.0,
            k_couple=0.35,
            k_shil=0.18,
            shil_harmonic=4 if alph == "phase4" else 2,
            prc_h2=0.04,
            prc_h3=0.14,
            noise_sigma=0.012,
        )
        ideal_fab = OscillatorFabric(n, edges, ideal_params, alphabet=alph, seed=7)
        g_codes, _ = train_dna_mutation(ideal_fab, ref_idx, in_idxs, out_idx, generations=100, pop_size=8)
        g_acc, g_fit = evaluate_xor(ideal_fab, ref_idx, in_idxs, out_idx)
        golden[alph] = g_codes
        print(f"  Golden Ideal-Die Genome [{alph:>7}]: acc={g_acc*100:5.1f}%, margin(cos)={g_fit:+.2f}", flush=True)

    print(
        f"\n{'Alphabet':>9} | {'model σ':>9} | {'Offline Deploy':>14} | "
        f"{'Local XOR EqProp':>18} | {'DNA Mutation (ES)':>18}",
        flush=True,
    )
    print("-" * 80, flush=True)

    n_dies = 8
    for alphabet in ["ternary", "signed4", "phase4"]:
        for sigma in [0.00, 0.05, 0.10, 0.15]:
            off_accs = []
            eq_accs = []
            dna_accs = []
            for die in range(n_dies):
                params = SiliconParams(
                    sigma_mismatch=sigma,
                    k_couple=0.35,
                    k_shil=0.18,
                    shil_harmonic=4 if alphabet == "phase4" else 2,
                    prc_h2=0.04,
                    prc_h3=0.14,
                    noise_sigma=0.012,
                )
                # 1. Offline-trained ideal genome deployed blindly on mismatched SKY130 silicon
                f_off = OscillatorFabric(n, edges, params, alphabet=alphabet, seed=200 + die)
                f_off.set_codes(golden[alphabet])
                a_off, _ = evaluate_xor(f_off, ref_idx, in_idxs, out_idx)
                off_accs.append(a_off)

                # 2. Local XOR EqProp in-situ training
                if alphabet in ("ternary", "signed4"):
                    f_eq = OscillatorFabric(n, edges, params, alphabet=alphabet, seed=200 + die)
                    train_local_xor_eqprop(f_eq, ref_idx, in_idxs, out_idx, epochs=75, beta=0.75, lr=0.65)
                    a_eq, _ = evaluate_xor(f_eq, ref_idx, in_idxs, out_idx)
                    eq_accs.append(a_eq)

                # 3. DNA-style 2-bit Mutation in-situ training
                f_dna = OscillatorFabric(n, edges, params, alphabet=alphabet, seed=200 + die)
                train_dna_mutation(f_dna, ref_idx, in_idxs, out_idx, generations=70, pop_size=6)
                a_dna, _ = evaluate_xor(f_dna, ref_idx, in_idxs, out_idx)
                dna_accs.append(a_dna)

            off_str = f"{statistics.mean(off_accs)*100:6.1f}% ({sum(1 for a in off_accs if a==1.0)}/{n_dies})"
            eq_str = (
                f"{statistics.mean(eq_accs)*100:6.1f}% ({sum(1 for a in eq_accs if a==1.0)}/{n_dies})"
                if eq_accs
                else f"{'(I/Q XOR req)':>18}"
            )
            dna_str = f"{statistics.mean(dna_accs)*100:6.1f}% ({sum(1 for a in dna_accs if a==1.0)}/{n_dies})"
            print(f"{alphabet:>9} | {sigma*100:8.1f}% | {off_str:>14} | {eq_str:>18} | {dna_str:>18}", flush=True)


# ---------------------------------------------------------------------------
# Experiment 3: Hardware Scaling Law (N = 9 -> 144, RK2 + dt-Convergence Check)
# ---------------------------------------------------------------------------
def run_experiment_3_scaling_law() -> None:
    print("\n" + "=" * 96, flush=True)
    print("EXPERIMENT 3: Phase model at two step sizes (N = 9 -> 144, RK2 Integrator)", flush=True)
    print("  Checks BOTH dt and dt/2 convergence, trailing-window lock stability, and unsettled cutoffs", flush=True)
    print("=" * 96, flush=True)

    print(
        f"{'N (Grid)':>10} | {'Topology':>11} | {'Deg':>4} | {'dt_used':>7} | {'dt, dt/2 locked':>16} | "
        f"{'Settle(dt)':>10} | {'Settle(dt/2)':>12} | {'Sync |R|':>8}",
        flush=True,
    )
    print("-" * 96, flush=True)

    for side in [3, 4, 6, 8, 12]:
        n = side * side
        grid_edges = build_grid_edges(side, side, kings=True)
        sw_edges = add_small_world_shortcuts(n, grid_edges, shortcuts_per_node=1, seed=42)

        for topo_name, edges in [("2D King", grid_edges), ("Small-World", sw_edges)]:
            settles_dt: List[float] = []
            settles_half: List[float] = []
            order_params: List[float] = []
            n_trials = 5
            dt_used = 0.0
            for trial in range(n_trials):
                params = SiliconParams(
                    sigma_mismatch=0.05,
                    k_couple=0.35,
                    k_shil=0.18,
                    prc_h2=0.04,
                    prc_h3=0.14,
                    noise_sigma=0.0,  # Deterministic check first for clean dt vs dt/2 convergence
                )
                rng = random.Random(900 + trial)
                init_th = [rng.uniform(-math.pi, math.pi) for _ in range(n)]

                # Run at stability-bounded dt
                fab1 = OscillatorFabric(n, edges, params, alphabet="ternary", seed=500 + trial)
                fab1.set_codes([1] * len(edges))
                dt1 = fab1.stable_dt(0.025)
                dt_used = dt1
                res1 = fab1.relax_detailed(
                    cycles=40.0, dt_cycles=dt1, clamped={0: 0.0}, init_theta=init_th, anneal_shil=True
                )

                # Independent timestep-halving verification at dt/2
                fab2 = OscillatorFabric(n, edges, params, alphabet="ternary", seed=500 + trial)
                fab2.set_codes([1] * len(edges))
                res2 = fab2.relax_detailed(
                    cycles=40.0, dt_cycles=dt1 * 0.5, clamped={0: 0.0}, init_theta=init_th, anneal_shil=True
                )

                if res1.settled and res1.settle_cycles is not None:
                    settles_dt.append(res1.settle_cycles)
                if res2.settled and res2.settle_cycles is not None:
                    settles_half.append(res2.settle_cycles)

                cx = sum(math.cos(t) for t in res1.theta) / n
                cy = sum(math.sin(t) for t in res1.theta) / n
                order_params.append(math.hypot(cx, cy))

            avg_deg = 2.0 * len(edges) / n
            avg_r = statistics.mean(order_params)
            s_dt_str = f"{statistics.mean(settles_dt):8.2f}c" if settles_dt else "UNSETTLED"
            s_h_str = f"{statistics.mean(settles_half):10.2f}c" if settles_half else "UNSETTLED"
            print(
                f"{n:4d} ({side:2d}x{side:<2d}) | {topo_name:>11} | {avg_deg:4.1f} | {dt_used:7.4f} | "
                f"{len(settles_dt)}/{n_trials}, {len(settles_half)}/{n_trials} | "
                f"{s_dt_str:>10} | {s_h_str:>12} | {avg_r:8.3f}",
                flush=True,
            )


if __name__ == "__main__":
    t0 = time.time()
    run_experiment_1_associative_memory()
    run_experiment_2_in_situ_learning()
    run_experiment_3_scaling_law()
    print(f"\nCompleted full suite in {time.time() - t0:.2f}s.", flush=True)
