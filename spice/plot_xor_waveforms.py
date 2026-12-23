"""Plot light-theme SKY130A BSIM4 single-die sequential XOR waveforms for web/blog."""

import argparse
from pathlib import Path
from typing import TypedDict

import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np
from numpy.typing import NDArray

Trace = NDArray[np.float64]


class Case(TypedDict):
    label: str
    truth: int
    phase: str
    w: tuple[float, float]


# 5iri.me paper-mono palette
PAPER = "#FBFBF8"
WASH = "#F4F4F0"
RULE = "#E0E0DA"
INK = "#17181C"
INK2 = "#33343A"
SOFT = "#6A6C70"
ACCENT = "#FF5500"
TEAL = "#0F766E"


def load_dat(path: Path) -> tuple[Trace, ...]:
    data = np.loadtxt(path)
    t_ns = data[:, 0] * 1e9
    dref = data[:, 1]
    dout = data[:, 2]
    xorbit = data[:, 3]
    sclk = data[:, 4]
    sel_a = data[:, 5]
    sel_b = data[:, 6]
    return t_ns, dref, dout, xorbit, sclk, sel_a, sel_b


def compute_window_metrics(
    t_ns: Trace,
    dref: Trace,
    dout: Trace,
    xorbit: Trace,
    sclk: Trace,
    t0: float,
    t1: float,
    truth: int,
) -> tuple[float, int, int, list[float], float]:
    mask = (t_ns >= t0) & (t_ns <= t1)
    ts = t_ns[mask]
    r = dref[mask]
    o = dout[mask]
    # Time-weighted integral matching ngspice `meas tran ... avg`
    mr = float(np.trapezoid(r * r, ts))
    mo = float(np.trapezoid(o * o, ts))
    nc = float(np.trapezoid(r * o, ts))
    corr = nc / np.sqrt(mr * mo)
    # Rising edges of sampleclk inside window
    ck = sclk[mask]
    cross = np.where((ck[:-1] < 0.9) & (ck[1:] >= 0.9))[0]
    edges = []
    good = 0
    for idx in cross:
        frac = (0.9 - ck[idx]) / (ck[idx + 1] - ck[idx])
        te = ts[idx] + frac * (ts[idx + 1] - ts[idx])
        if te + 2.0 <= t1:
            edges.append(te)
            val = float(np.interp(te + 2.0, t_ns, xorbit))
            if (truth == 1 and val >= 1.62) or (truth == 0 and val <= 0.18):
                good += 1
    # Ref frequency from zero-crossings
    rz = np.where((r[:-1] < 0.0) & (r[1:] >= 0.0))[0]
    if len(rz) >= 2:
        t_first = ts[rz[0]] + (-r[rz[0]]) * (ts[rz[0] + 1] - ts[rz[0]]) / (r[rz[0] + 1] - r[rz[0]])
        t_last = ts[rz[-1]] + (-r[rz[-1]]) * (ts[rz[-1] + 1] - ts[rz[-1]]) / (r[rz[-1] + 1] - r[rz[-1]])
        f_ref_mhz = 1e3 * (len(rz) - 1) / (t_last - t_first)
    else:
        f_ref_mhz = float("nan")
    return corr, len(edges), good, edges, f_ref_mhz


def plot_waveforms(dat_path: Path, out_paths: list[Path]) -> None:
    t_ns, dref, dout, xorbit, sclk, sel_a, sel_b = load_dat(dat_path)

    cases: list[Case] = [
        {
            "label": "(0, 0) → 0",
            "truth": 0,
            "phase": "in-phase (0°)",
            "w": (720.0, 1040.0),
        },
        {
            "label": "(0, 1) → 1",
            "truth": 1,
            "phase": "anti-phase (180°)",
            "w": (1680.0, 2000.0),
        },
        {
            "label": "(1, 0) → 1",
            "truth": 1,
            "phase": "anti-phase (180°)",
            "w": (2640.0, 2960.0),
        },
        {
            "label": "(1, 1) → 0",
            "truth": 0,
            "phase": "in-phase (0°)",
            "w": (3600.0, 3920.0),
        },
    ]

    metrics = []
    for c in cases:
        t0, t1 = c["w"]
        metrics.append(compute_window_metrics(t_ns, dref, dout, xorbit, sclk, t0, t1, c["truth"]))

    f_ref_avg = float(np.mean([m[4] for m in metrics]))
    total_samples = sum(m[1] for m in metrics)
    total_good = sum(m[2] for m in metrics)

    mpl.rcParams.update(
        {
            "font.family": "monospace",
            "font.monospace": ["DejaVu Sans Mono", "Liberation Mono", "monospace"],
            "axes.edgecolor": RULE,
            "axes.linewidth": 0.9,
            "xtick.color": SOFT,
            "ytick.color": SOFT,
            "text.color": INK,
            "figure.facecolor": PAPER,
            "axes.facecolor": PAPER,
        }
    )

    fig = plt.figure(figsize=(11.2, 7.0), dpi=220, facecolor=PAPER)
    gs = fig.add_gridspec(
        3,
        2,
        height_ratios=[0.95, 1.15, 1.15],
        hspace=0.50,
        wspace=0.14,
        left=0.075,
        right=0.968,
        top=0.845,
        bottom=0.08,
    )

    # Top banner: full 3.94 us single-die DFF output trace
    ax_top = fig.add_subplot(gs[0, :])
    ax_top.set_facecolor(PAPER)
    t_us = t_ns * 1e-3

    for c, m in zip(cases, metrics, strict=True):
        t0, t1 = c["w"]
        ax_top.axvspan(t0 * 1e-3, t1 * 1e-3, color=WASH, zorder=0)
        ax_top.axvline(t0 * 1e-3, color=RULE, lw=0.8, ls=":", zorder=1)
        ax_top.axvline(t1 * 1e-3, color=RULE, lw=0.8, ls=":", zorder=1)
        mid = 0.5 * (t0 + t1) * 1e-3
        badge_color = ACCENT if c["truth"] == 1 else TEAL
        ax_top.text(
            mid,
            2.12,
            f"{c['label']} ({m[2]}/{m[1]} DFF)",
            ha="center",
            va="bottom",
            fontsize=8.0,
            fontweight="bold",
            color=badge_color,
        )

    # Plot DFF Q_OUT boldly
    ax_top.plot(t_us, xorbit, color=INK, lw=1.6, zorder=3, label="Physical DFF Q_OUT (V)")
    # Mark every scored DFF sample point
    for c, m in zip(cases, metrics, strict=True):
        edges = np.array(m[3])
        vals = np.interp(edges + 2.0, t_ns, xorbit)
        color = ACCENT if c["truth"] == 1 else TEAL
        ax_top.scatter(
            (edges + 2.0) * 1e-3,
            vals,
            s=14,
            color=color,
            zorder=4,
            edgecolors=PAPER,
            linewidths=0.4,
        )

    ax_top.set_xlim(0.0, 4.02)
    ax_top.set_ylim(-0.22, 2.52)
    ax_top.set_yticks([0.0, 1.8])
    ax_top.set_yticklabels(["0 V", "1.8 V"], fontsize=8.2)
    ax_top.set_xlabel(
        "Single-die sequential run time (µs)  —  shaded bands are 320 ns readout windows",
        fontsize=8.2,
        color=SOFT,
        labelpad=4,
    )
    ax_top.set_ylabel("DFF bit", fontsize=8.5, color=INK2)
    ax_top.grid(axis="y", color=RULE, lw=0.6, alpha=0.8)
    ax_top.spines["top"].set_visible(False)
    ax_top.spines["right"].set_visible(False)
    ax_top.tick_params(axis="x", labelsize=8.2)

    # Bottom 2x2: zoomed differential phase waveforms (150 ns = ~5 cycles per window)
    positions = [(1, 0), (1, 1), (2, 0), (2, 1)]
    for (row, col), c, m in zip(positions, cases, metrics, strict=True):
        ax = fig.add_subplot(gs[row, col])
        t0, t1 = c["w"]
        # Zoom to clean 150 ns slice near the middle of the settled measurement window
        z0 = t0 + 80.0
        z1 = z0 + 150.0
        mask = (t_ns >= z0) & (t_ns <= z1)
        ts = t_ns[mask] - z0

        ax.axhline(0.0, color=RULE, lw=0.9, zorder=1)
        ax.plot(
            ts,
            dref[mask],
            color=INK,
            lw=1.35,
            ls="--",
            alpha=0.82,
            zorder=2,
        )
        out_color = ACCENT if c["truth"] == 1 else TEAL
        ax.plot(
            ts,
            dout[mask],
            color=out_color,
            lw=2.0,
            zorder=3,
        )

        # Mark quadrature DFF sampling instants inside this zoom
        edges_in = [e - z0 for e in m[3] if z0 <= e <= z1]
        if edges_in:
            out_at_e = np.interp(np.array(edges_in) + z0, t_ns, dout)
            ax.scatter(
                edges_in,
                out_at_e,
                s=22,
                color=out_color,
                edgecolors=PAPER,
                linewidths=0.7,
                zorder=4,
            )

        corr = m[0]
        ax.set_title(
            f"{c['label']}  ·  {c['phase']}  ·  corr = {corr:+.3f}",
            loc="left",
            fontsize=8.6,
            fontweight="bold",
            color=INK,
            pad=5,
        )
        ax.set_xlim(0.0, 150.0)
        ax.set_ylim(-1.85, 1.85)
        ax.set_yticks([-1.5, 0.0, 1.5])
        ax.tick_params(labelsize=8.0)
        ax.grid(color=RULE, lw=0.55, alpha=0.75)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)

        if col == 0:
            ax.set_ylabel("Diff. voltage (V)", fontsize=8.3, color=INK2)
        else:
            ax.set_yticklabels([])
        if row == 2:
            ax.set_xlabel("Settled window slice (ns)", fontsize=8.3, color=SOFT)

    # Clean shared horizontal legend strip in the header (no waveform occlusion)
    from matplotlib.lines import Line2D

    handles = [
        Line2D([0], [0], color=INK, lw=1.35, ls="--", alpha=0.85, label="REF V(I+ − I−)"),
        Line2D([0], [0], color=TEAL, lw=2.0, label="OUT in-phase (bit 0)"),
        Line2D([0], [0], color=ACCENT, lw=2.0, label="OUT anti-phase (bit 1)"),
        Line2D(
            [0],
            [0],
            marker="o",
            color="none",
            markerfacecolor=INK2,
            markeredgecolor=PAPER,
            markersize=5.5,
            label="DFF clock edge",
        ),
    ]
    fig.legend(
        handles=handles,
        loc="upper left",
        bbox_to_anchor=(0.068, 0.903),
        ncol=4,
        frameon=False,
        fontsize=8.0,
        columnspacing=1.6,
        handlelength=2.1,
    )

    fig.text(
        0.075,
        0.958,
        "Same-die sequential 4-input XOR on SKY130A BSIM4 (TT, 27 °C, 1.8 V)",
        fontsize=12.0,
        fontweight="bold",
        color=INK,
    )
    fig.text(
        0.075,
        0.922,
        f"One physical die (0% mismatch) · AC-coupled 2×6 µm MIM SHIL · f_ref = {f_ref_avg:.1f} MHz (2f₀ = {2 * f_ref_avg:.1f} MHz) · {total_good}/{total_samples} DFF samples · 3.63 nJ (0.91 nJ/XOR)",
        fontsize=8.2,
        color=SOFT,
    )

    for out in out_paths:
        out.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(out, dpi=220, facecolor=PAPER)
        print(f"Wrote {out}")
    plt.close(fig)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--dat", type=Path, required=True)
    p.add_argument("--out", type=Path, action="append", required=True)
    args = p.parse_args()
    plot_waveforms(args.dat, args.out)


if __name__ == "__main__":
    main()
