"""Phase-model experiments. Assertions test invariants, not accuracy or silicon."""
from __future__ import annotations

import itertools
import math
import random
import statistics
import time
from typing import List, Tuple

import recall
from oscillator_fabric import (
    OscillatorFabric,
    SiliconParams,
    binary_readout,
    rev1_xor_affinity,
    wrap_angle,
    xor_phase_detector,
    xor_quad_detector,
)
from run_experiments import (
    XOR_DATASET,
    build_rev1_compute_graph,
    evaluate_xor,
    train_dna_mutation,
)


# ---------------------------------------------------------------------------
# Part 1: Dual I/Q XOR Detector Assertions, +jK Pair, Discrete-Loss Audit &
#         Exact Rev-1 {0, +K, -K, +jK} 8-Die Self-Calibration Benchmark
# ---------------------------------------------------------------------------
def verify_dual_xor_and_plus_j_pair() -> None:
    print("=" * 84)
    print("PART 1A: Dual I/Q XOR Detector & Two-Oscillator +jK (90 deg) Verification")
    print("=" * 84)

    # 1. Exact cardinal-angle identities & lead/lag separation
    for deg in (0, 90, 180, 270):
        rad = math.radians(deg)
        xi = xor_phase_detector(0.0, rad)
        xq = xor_quad_detector(0.0, rad)
        assert abs(xi - math.cos(rad)) < 1e-12, f"I-XOR mismatch at {deg} deg: {xi}"
        assert abs(xq - math.sin(rad)) < 1e-12, f"Q-XOR mismatch at {deg} deg: {xq}"
    # Confirm single I-XOR is blind to +90 vs -90, while Q-XOR cleanly separates them
    assert abs(xor_phase_detector(0.0, math.pi / 2) - xor_phase_detector(0.0, -math.pi / 2)) < 1e-12
    assert xor_quad_detector(0.0, math.pi / 2) == 1.0
    assert xor_quad_detector(0.0, -math.pi / 2) == -1.0
    print("  [PASS] Cardinal angles: I-XOR == cos(dphi), Q-XOR == sin(dphi) at 0/90/180/270 deg.")
    print("  [PASS] Lead/lag separation: I-XOR(+90)==I-XOR(-90)==0.0; Q-XOR(+90)=+1.0, Q-XOR(-90)=-1.0.")

    # 2. Two-oscillator +jK (code=3 in rev1_dna) lock test (0% and 5% detuning)
    for df_pct in (0.0, 5.0):
        params = SiliconParams(
            sigma_mismatch=0.0,
            k_couple=0.35,
            k_shil=0.0,
            prc_h2=0.04,
            prc_h3=0.14,
            noise_sigma=0.0,
        )
        fab = OscillatorFabric(2, [(0, 1)], params, alphabet="rev1_dna", seed=1)
        fab.df = [0.0, df_pct / 100.0]
        fab.set_codes([3])  # +jK: favors theta_1 - theta_0 = +90 deg
        res = fab.relax_detailed(cycles=20.0, dt_cycles=0.02, clamped={0: 0.0}, init_theta=[0.0, -0.4])
        dphi_deg = math.degrees(wrap_angle(res.theta[1] - res.theta[0]))
        assert res.settled, f"+jK pair failed to settle at df={df_pct}%"
        if df_pct == 0.0:
            assert abs(dphi_deg - 90.0) < 0.5, f"Expected +90 deg, got {dphi_deg:.2f} deg"
        else:
            assert 85.0 < dphi_deg < 105.0, f"Detuned +jK out of range: {dphi_deg:.2f} deg"
        print(
            f"  [PASS] 2-osc +jK lock (df={df_pct:3.1f}%): dphi = {dphi_deg:+6.2f} deg, "
            f"settled in {res.settle_cycles:.2f} cycles"
        )


def _xor_loss(fab: OscillatorFabric, ref_idx: int, in_idxs: List[int], out_idx: int, cycles: float = 14.0) -> float:
    """Smooth cosine alignment loss in [0, 8]: sum (1 - cos(theta_out - target))."""
    neutral = [math.pi / 2.0] * fab.n
    loss = 0.0
    for (p1, p2), target in XOR_DATASET:
        clamped = {ref_idx: 0.0, in_idxs[0]: p1, in_idxs[1]: p2}
        res = fab.relax_detailed(
            cycles=cycles,
            dt_cycles=0.05,
            clamped=clamped,
            init_theta=neutral,
            anneal_shil=False,
        )
        loss += 1.0 - math.cos(res.theta[out_idx] - target)
    return loss


def audit_dual_xor_vs_discrete_loss() -> None:
    print("\n" + "=" * 84)
    print("PART 1B: Dual I/Q XOR EqProp Update vs. Exact Discrete Loss Change (Rev-1 Alphabet)")
    print("  Comparing hardware-observable triangular I/Q XOR scores against brute-force")
    print("  loss change L(code=c) - L(code_curr) across all 4 legal codes {0,+K,-K,+jK}")
    print("=" * 84)

    n, edges, ref_idx, in_idxs, out_idx = build_rev1_compute_graph()
    neutral = [math.pi / 2.0] * n

    def ideal_affinity(code: int, theta_u: float, theta_v: float) -> float:
        c = code % 4
        if c == 0:
            return 0.0
        if c == 1:
            return math.cos(theta_v - theta_u)
        if c == 2:
            return -math.cos(theta_v - theta_u)
        return math.sin(theta_v - theta_u)

    for mode, use_ideal in (("one_sided_xor", False), ("centered_xor", False), ("centered_cos", True)):
        improving_top1 = 0
        total_improving_edges = 0
        code_pair_agree = 0
        code_pair_total = 0

        for die in range(4):
            params = SiliconParams(
                sigma_mismatch=0.05,
                k_couple=0.35,
                k_shil=0.0,  # SHIL OFF during smooth nudge phase
                prc_h2=0.04,
                prc_h3=0.14,
                noise_sigma=0.0,
            )
            fab = OscillatorFabric(n, edges, params, alphabet="rev1_dna", seed=300 + die)
            rng = random.Random(500 + die)
            base_codes = [rng.randrange(4) for _ in edges]
            fab.set_codes(base_codes)
            base_loss = _xor_loss(fab, ref_idx, in_idxs, out_idx)

            # Collect free, +beta, -beta trajectories once per pattern
            beta = 0.45
            xor_scores = [[0.0] * 4 for _ in edges]
            for (p1, p2), target in XOR_DATASET:
                clamped = {ref_idx: 0.0, in_idxs[0]: p1, in_idxs[1]: p2}
                th_f = fab.relax_detailed(cycles=14.0, dt_cycles=0.05, clamped=clamped, init_theta=neutral).theta
                th_p = fab.relax_detailed(
                    cycles=10.0, dt_cycles=0.05, clamped=clamped, nudges={out_idx: (target, beta)}, init_theta=th_f
                ).theta
                if mode.startswith("centered"):
                    th_m = fab.relax_detailed(
                        cycles=10.0,
                        dt_cycles=0.05,
                        clamped=clamped,
                        nudges={out_idx: (wrap_angle(target + math.pi), beta)},
                        init_theta=th_f,
                    ).theta
                else:
                    th_m = th_f

                aff_fn = ideal_affinity if use_ideal else rev1_xor_affinity
                for eidx, e in enumerate(fab.edges):
                    for c in range(4):
                        a_p = aff_fn(c, th_p[e.u], th_p[e.v])
                        a_m = aff_fn(c, th_m[e.u], th_m[e.v])
                        xor_scores[eidx][c] += a_p - a_m

            # Brute-force test all 4 legal codes on every edge
            for eidx in range(len(edges)):
                c0 = base_codes[eidx]
                true_gains = []
                for c in range(4):
                    if c == c0:
                        true_gains.append(0.0)
                        continue
                    trial = list(base_codes)
                    trial[eidx] = c
                    fab.set_codes(trial)
                    l_c = _xor_loss(fab, ref_idx, in_idxs, out_idx)
                    true_gains.append(base_loss - l_c)  # >0 means loss decreased
                fab.set_codes(base_codes)

                # Relative predicted gain over current code c0
                pred_gains = [xor_scores[eidx][c] - xor_scores[eidx][c0] for c in range(4)]

                # Pairwise sign agreement on nontrivial changes (|true_gain| > 0.02)
                for c in range(4):
                    if c == c0 or abs(true_gains[c]) < 0.02:
                        continue
                    code_pair_total += 1
                    if pred_gains[c] * true_gains[c] > 0:
                        code_pair_agree += 1

                # Does top-1 predicted alternative actually decrease loss?
                if max(true_gains) > 0.02:
                    total_improving_edges += 1
                    best_pred = max(range(4), key=lambda c: pred_gains[c])
                    if true_gains[best_pred] > 0.0:
                        improving_top1 += 1

        sign_pct = 100.0 * code_pair_agree / max(1, code_pair_total)
        top1_pct = 100.0 * improving_top1 / max(1, total_improving_edges)
        print(
            f"  Mode={mode:>13}: pairwise sign agreement = {code_pair_agree:3d}/{code_pair_total:<3d} "
            f"({sign_pct:5.1f}%) | top-1 predicted move lowers loss = {improving_top1:2d}/{total_improving_edges:<2d} ({top1_pct:5.1f}%)"
        )
        assert sign_pct >= 60.0 and top1_pct >= 70.0, f"Low agreement in {mode}: {sign_pct:.1f}% / {top1_pct:.1f}%"


def train_rev1_dual_xor_eqprop(
    fab: OscillatorFabric,
    ref_idx: int,
    in_idxs: List[int],
    out_idx: int,
    epochs: int = 45,
    beta: float = 0.6,
    lr: float = 0.55,
) -> Tuple[List[int], int]:
    """
    In-situ Centered Dual I/Q XOR EqProp for the exact Rev-1 alphabet {0,+K,-K,+jK}.
    Maintains a 4-state local accumulator per synapse driven purely by
    hardware-observable I-tap and Q-tap 1-gate XOR phase detectors, with SHIL OFF
    during learning nudges and SHIL ON at readout evaluation.
    """
    num_edges = len(fab.edges)
    rng = random.Random(fab.rng.randrange(10**9))
    acc = [[rng.uniform(-0.25, 0.25) for _ in range(4)] for _ in range(num_edges)]
    neutral = [math.pi / 2.0] * fab.n
    saved_shil = fab.params.k_shil

    best_score = -1e9
    best_codes = [max(range(4), key=lambda c: a[c]) for a in acc]
    solved_epoch = -1

    for ep in range(epochs):
        codes = [max(range(4), key=lambda c: a[c]) for a in acc]
        fab.set_codes(codes)
        grad = [[0.0] * 4 for _ in range(num_edges)]

        # Smooth learning pass with SHIL disabled so hidden phases carry analog gradients
        fab.params.k_shil = 0.0
        for (p1, p2), target in XOR_DATASET:
            clamped = {ref_idx: 0.0, in_idxs[0]: p1, in_idxs[1]: p2}
            th_f = fab.relax_detailed(
                cycles=8.0, dt_cycles=0.05, clamped=clamped, init_theta=neutral, track_settling=False
            ).theta
            th_p = fab.relax_detailed(
                cycles=5.5,
                dt_cycles=0.05,
                clamped=clamped,
                nudges={out_idx: (target, beta)},
                init_theta=th_f,
                track_settling=False,
            ).theta
            th_m = fab.relax_detailed(
                cycles=5.5,
                dt_cycles=0.05,
                clamped=clamped,
                nudges={out_idx: (wrap_angle(target + math.pi), beta)},
                init_theta=th_f,
                track_settling=False,
            ).theta
            for eidx, e in enumerate(fab.edges):
                for c in range(4):
                    grad[eidx][c] += rev1_xor_affinity(c, th_p[e.u], th_p[e.v]) - rev1_xor_affinity(
                        c, th_m[e.u], th_m[e.v]
                    )

        # Evaluate periodically with real 2f0 SHIL enabled
        if (ep + 1) % 5 == 0 or ep == epochs - 1:
            fab.params.k_shil = saved_shil
            eval_acc, eval_al = evaluate_xor(fab, ref_idx, in_idxs, out_idx, cycles=10.0, dt_cycles=0.05)
            score = eval_acc * 2.0 + eval_al
            if score > best_score:
                best_score = score
                best_codes = list(codes)
            if eval_acc == 1.0 and eval_al > 0.75:
                solved_epoch = ep + 1
                best_codes = list(codes)
                break

        for eidx in range(num_edges):
            for c in range(4):
                acc[eidx][c] = max(-2.0, min(2.0, 0.96 * acc[eidx][c] + lr * (grad[eidx][c] / 4.0)))

    fab.params.k_shil = saved_shil
    fab.set_codes(best_codes)
    return best_codes, solved_epoch


def run_rev1_alphabet_benchmark() -> None:
    print("\n" + "=" * 84, flush=True)
    print("PART 1C: Four-state model {0, +K, -K, +jK}, eight simulated mismatch draws", flush=True)
    print("  Code 3 means a quarter turn here. The 4x4 hardware specification reserves it.", flush=True)
    print("=" * 84, flush=True)

    n, edges, ref_idx, in_idxs, out_idx = build_rev1_compute_graph()
    ideal_params = SiliconParams(
        sigma_mismatch=0.0,
        k_couple=0.35,
        k_shil=0.18,
        shil_harmonic=2,  # Real Rev-1 2f0 pump!
        prc_h2=0.04,
        prc_h3=0.14,
        noise_sigma=0.012,
    )
    ideal_fab = OscillatorFabric(n, edges, ideal_params, alphabet="rev1_dna", seed=7)
    golden, _ = train_dna_mutation(ideal_fab, ref_idx, in_idxs, out_idx, generations=70, pop_size=6, cycles=9, dt_cycles=0.05)
    g_acc, g_fit = evaluate_xor(ideal_fab, ref_idx, in_idxs, out_idx)
    code_counts = {c: golden.count(c) for c in range(4)}
    print(
        f"  Golden Ideal-Die Genome [rev1_dna]: acc={g_acc*100:5.1f}%, cos={g_fit:+.2f}, code counts={code_counts}",
        flush=True,
    )

    print(
        f"\n{'Alphabet':>9} | {'model σ':>9} | {'Offline Deploy':>14} | "
        f"{'Dual I/Q EqProp':>18} | {'DNA Mutation (ES)':>18}",
        flush=True,
    )
    print("-" * 80, flush=True)

    n_dies = 8
    for sigma in (0.00, 0.05, 0.10, 0.15):
        off_accs, eq_accs, dna_accs = [], [], []
        for die in range(n_dies):
            params = SiliconParams(
                sigma_mismatch=sigma,
                k_couple=0.35,
                k_shil=0.18,
                shil_harmonic=2,
                prc_h2=0.04,
                prc_h3=0.14,
                noise_sigma=0.012,
            )
            f_off = OscillatorFabric(n, edges, params, alphabet="rev1_dna", seed=200 + die)
            f_off.set_codes(golden)
            a_off, _ = evaluate_xor(f_off, ref_idx, in_idxs, out_idx, cycles=12.0, dt_cycles=0.05)
            off_accs.append(a_off)

            f_eq = OscillatorFabric(n, edges, params, alphabet="rev1_dna", seed=200 + die)
            train_rev1_dual_xor_eqprop(f_eq, ref_idx, in_idxs, out_idx, epochs=45)
            a_eq, _ = evaluate_xor(f_eq, ref_idx, in_idxs, out_idx, cycles=12.0, dt_cycles=0.05)
            eq_accs.append(a_eq)

            f_dna = OscillatorFabric(n, edges, params, alphabet="rev1_dna", seed=200 + die)
            train_dna_mutation(f_dna, ref_idx, in_idxs, out_idx, generations=45, pop_size=5, cycles=9, dt_cycles=0.05)
            a_dna, _ = evaluate_xor(f_dna, ref_idx, in_idxs, out_idx, cycles=12.0, dt_cycles=0.05)
            dna_accs.append(a_dna)

        off_s = f"{statistics.mean(off_accs)*100:6.1f}% ({sum(a==1.0 for a in off_accs)}/{n_dies})"
        eq_s = f"{statistics.mean(eq_accs)*100:6.1f}% ({sum(a==1.0 for a in eq_accs)}/{n_dies})"
        dna_s = f"{statistics.mean(dna_accs)*100:6.1f}% ({sum(a==1.0 for a in dna_accs)}/{n_dies})"
        print(f"{'rev1_dna':>9} | {sigma*100:8.1f}% | {off_s:>14} | {eq_s:>18} | {dna_s:>18}", flush=True)


# ---------------------------------------------------------------------------
# Part 2: Frozen Ternary-Weight Binary-Input Neuron (|S| = 1..3 vs Detuning)
# ---------------------------------------------------------------------------
def run_frozen_ternary_neuron_suite() -> None:
    print("\n" + "=" * 84)
    print("PART 2: Frozen Ternary-Weight Binary-Input Neuron (1.58-Bit / BitNet Inference)")
    print("  dtheta/dt = df + K * sum_j w_j * PRC(phi_j - theta), 90 deg reset, SHIL OFF")
    print("=" * 84)

    # 2A. Exhaustive 216-combination 3-input verification (both ideal sine & CMOS PRC)
    for label, h2, h3 in (("Ideal Sine", 0.0, 0.0), ("CMOS PRC (h3=0.14)", 0.04, 0.14)):
        edges = [(0, 3), (1, 3), (2, 3)]
        params = SiliconParams(
            sigma_mismatch=0.0, k_couple=0.20, k_shil=0.0, prc_h2=h2, prc_h3=h3, noise_sigma=0.0
        )
        fab = OscillatorFabric(4, edges, params, alphabet="ternary", seed=1)
        code_map = {0: 0, 1: 1, -1: 2}
        non_ties = 0
        correct = 0
        ties = 0
        for xs in itertools.product((-1, 1), repeat=3):
            for ws in itertools.product((-1, 0, 1), repeat=3):
                s_val = sum(w * x for w, x in zip(ws, xs, strict=True))
                if s_val == 0:
                    ties += 1
                    continue
                non_ties += 1
                fab.set_codes([code_map[w] for w in ws])
                clamped = {i: (0.0 if x == 1 else math.pi) for i, x in enumerate(xs)}
                res = fab.relax_detailed(cycles=15.0, dt_cycles=0.03, clamped=clamped, init_theta=[0, 0, 0, math.pi / 2])
                pred = binary_readout(res.theta[3], 0.0)
                if pred == (1 if s_val > 0 else -1):
                    correct += 1
        assert non_ties == 160 and ties == 56 and correct == 160, f"{label}: {correct}/{non_ties}"
        print(f"  [PASS] Exhaustive 3-input check [{label:>18}]: {correct}/160 non-ties exact, {ties} ties.")

    # 2B. Minimum nonzero margin |S| = 1, 2, 3 vs detuning & fan-in F (K_per_edge = 0.06, ~5% locking/edge)
    # Note: with K = 0.06 per active edge, analytical ideal-sine lock cliff for |S| is df_max = |S| * K!
    print("\n  Margin |S| vs. Detuning Cliff (K_edge = 0.06 -> ideal cliff = |S| * 6.0%):")
    print(f"  {'Model':>10} | {'Fan-in F':>8} | {'Margin |S|':>10} | {'Max df% (100% ok)':>17} | {'Settle @ df=0%':>14} | {'Settle @ df=3%':>14}")
    print("  " + "-" * 80)

    k_edge = 0.06
    for label, h2, h3 in (("Ideal Sine", 0.0, 0.0), ("CMOS PRC", 0.04, 0.14)):
        for fan_in, margin in ((3, 1), (5, 1), (9, 1), (5, 3)):
            # Construct fan_in inputs all = +1, weights with (fan_in+margin)//2 of +1 and rest -1 -> sum = +margin
            n_pos = (fan_in + margin) // 2
            n_neg = fan_in - n_pos
            codes = [1] * n_pos + [2] * n_neg
            edges = [(i, fan_in) for i in range(fan_in)]
            clamped = {i: 0.0 for i in range(fan_in)}

            settled: dict[int, float] = {}
            for df_pct in range(21):
                times = []
                for sign_df in (+1.0, -1.0):
                    params = SiliconParams(
                        sigma_mismatch=0.0, k_couple=k_edge, k_shil=0.0, prc_h2=h2, prc_h3=h3, noise_sigma=0.0
                    )
                    fab = OscillatorFabric(fan_in + 1, edges, params, alphabet="ternary", seed=1)
                    fab.df = [0.0] * fan_in + [sign_df * df_pct / 100.0]
                    fab.set_codes(codes)
                    init_th = [0.0] * fan_in + [math.pi / 2.0]
                    res = fab.relax_detailed(cycles=35.0, dt_cycles=0.02, clamped=clamped, init_theta=init_th)
                    pred = binary_readout(res.theta[fan_in], 0.0)
                    if res.settle_cycles is not None and pred == 1:
                        times.append(res.settle_cycles)
                if len(times) == 2:
                    settled[df_pct] = statistics.mean(times)
            limit = f"{max(settled):15.1f}%" if settled else "none"
            labels = [f"{settled[d]:12.2f}c" if d in settled else "     UNLOCKED" for d in (0, 3)]
            print(f"  {label:>10} | {fan_in:8d} | {margin:10d} | {limit}  | {labels[0]} | {labels[1]}")


def verify_recall() -> None:
    """Replay the historical seeds against the fixed benchmark in recall.py."""
    edges = recall.graph()
    program = recall.codes(recall.weights(recall.PICTURES, edges))
    for flips in (2, 3):
        for sigma in (0.00, 0.02, 0.05):
            errors = []
            for die in range(10):
                params = SiliconParams(sigma_mismatch=sigma, k_couple=0.20, k_shil=0.22, noise_sigma=0.01)
                tile = OscillatorFabric(16, edges, params, "ternary", seed=700 + die)
                tile.set_codes(program)
                for index, target in enumerate(recall.WORDS):
                    rng = random.Random(die * 31 + index * 7 + flips)
                    cue = target ^ sum(1 << (15 - i) for i in rng.sample(range(16), flips))
                    errors.append((recall.phase_recall(cue, tile) ^ target).bit_count())
            print(f"{flips} flips, mismatch {sigma:.0%}, {errors.count(0)}/{len(errors)} exact, "
                  f"mean bits = {16 - statistics.mean(errors):.2f}/16")


def main() -> None:
    t0 = time.time()
    verify_dual_xor_and_plus_j_pair()
    audit_dual_xor_vs_discrete_loss()
    run_rev1_alphabet_benchmark()
    run_frozen_ternary_neuron_suite()
    verify_recall()
    print(f"\nFinished phase experiments in {time.time() - t0:.1f}s.")


if __name__ == "__main__":
    main()
