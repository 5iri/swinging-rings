"""Test a shared transistor steering block on the original XOR and Max-Cut workloads."""

import argparse
import json
import math
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from types import SimpleNamespace

import run_tile4x4 as tile
import xor_clocked
from recall import Edge
from run_sky130 import INIT, PDK, SPICE, rising_edges
from run_xor_samedie import parse_scalars

Workload = tuple[SimpleNamespace, list[int], list[int], list[Edge], int]


def replace_line(deck: str, name: str, replacement: str) -> str:
    deck, count = re.subn(rf"(?im)^{name}\s+[^\n]*$", lambda _: replacement, deck)
    if count != 1:
        raise ValueError(f"expected one {name} in original bench")
    return deck


def task_deck(folder: Path, args: argparse.Namespace, library: Path) -> tuple[Workload | None, str]:
    if args.task == "cut":
        a = SimpleNamespace(
            task="cut",
            temp=args.temp,
            seed=0,
            shortcut=False,
            cue_seed=13,
            vk=0.72,
            offset=0,
            ref_bias=0.72,
            amplitude=0,
            hardwired=False,
            pattern=0,
        )
        edges = tile.graph(False)
        cue, weights, optimum = tile.workload(a, edges)
        tile.generate(folder, a, cue, weights, edges, library)
        deck = (folder / "bench.spice").read_text()
        deck = replace_line(deck, "Vbias", "")
        deck = replace_line(deck, "Vrefbias", "")
        deck = deck.replace("Xref rip rin rqp rqn vref_bias", "Xref rip rin rqp rqn vb")
        # Retain cue timing. A rail-driven CMOS transmission gate switches the mirror bias.
        deck = replace_line(
            deck,
            "Vcouple",
            """Vcouple go 0 PWL(0 0 201n 0 210n 1.8)
Xgp gob go vdd vdd sky130_fd_pr__pfet_01v8 w=1 l=0.15
Xgn gob go 0 0 sky130_fd_pr__nfet_01v8 w=0.5 l=0.15
Xkg vb vk go gob vdd 0 ps_gate
Xk0 0 vk gob go vdd 0 ps_gate""",
        )
        deck = replace_line(deck, "Venv", f"Venv env 0 PWL(0 0 500n 0 700n {args.enable * 1.8})")
        deck = replace_line(deck, "Barr", "Xps refp refn refqp refqn env vb va vdd 0 ps_shil")
        ring, vb, va = "xo0", "vb", "va"
        windows = (("pre", "250n", "490n"), ("post", "1400n", "1800n"))
        workload = (a, cue, weights, edges, optimum)
    else:
        deck = (SPICE / "tb_xor_samedie.spice").read_text()
        if args.reverse:
            deck = deck.replace(".param reverse_order=0", ".param reverse_order=1")
        deck = deck.replace(
            '.include "models_bsim3.spice"',
            f'.lib "{library}" tt\n.option scale=1u\n.param buf_input_scale=0.55\n.temp {args.temp}',
        )
        deck = replace_line(deck, "Vbias", "")
        deck = replace_line(deck, "Vkbias", "")
        deck = deck.replace(" vk_bias vdd vss coupler_", " vbias vdd vss coupler_")
        deck = replace_line(
            deck,
            "Bvb_arr",
            "Xps o0_ip o0_in o0_qp o0_qn shil_env vbias vbias_arr vdd vss ps_shil",
        )
        start = deck.index("Venv shil_env")
        end = deck.index(")", start)
        deck = deck[:start] + deck[start:end].replace(" 1.0", f" {args.enable * 1.8:.1f}") + deck[end:]
        ring, vb, va = "xo8", "vbias", "vbias_arr"
        windows = (("pre", "170n", "355n"), ("post", "560n", "880n"))
        workload = None
    if args.cross_output:
        # Exchange both physical output pad labels throughout the circuit, leaving
        # the original port-level truth-table checker and REF polarity untouched.
        circuit, control = deck.split(".control", 1)
        circuit = re.sub(
            r"\bout_[pn]\b",
            lambda m: {"out_p": "out_n", "out_n": "out_p"}[m[0]],
            circuit,
        )
        deck = circuit + ".control" + control
    deck = deck.replace(
        '.include "cells.spice"',
        '.include "cells.spice"\n.include "physical_shil.spice"',
    )
    if args.clocked_io:
        shutil.copyfile(SPICE / "phase_io.spice", folder / "phase_io.spice")
        deck = xor_clocked.connect(deck, args.reverse, args.isolate_inputs)
    # Sense actual current through the main tail of each of four stages, without
    # adding a load to the bias net. op reporting uses the same output ring in both windows.
    cells = (SPICE / "cells.spice").read_text()
    if args.coupler_scale != 1:
        # The signed, one-way, disabled and matching banks share this tail width.
        cells, changed = re.subn(
            r"(?im)^([.]subckt coupler_.*? w_tail=)1[.]2u",
            lambda m: f"{m[1]}{1.2 * args.coupler_scale:g}u",
            cells,
        )
        if changed != 6:
            raise ValueError(f"expected six coupler definitions; found {changed}")
    if args.mode == "ac":
        source = "refp refn refqp refqn env" if workload else "o0_ip o0_in o0_qp o0_qn shil_env"
        deck = replace_line(
            deck,
            "Xps",
            f"Xps {source} {vb} driver vdd 0 ps_acshil\nVcap driver injection 0",
        )
        if args.boost:
            deck = replace_line(
                deck,
                "Vcap",
                "Xboost driver boosted vdd 0 ps_boost\nVcap boosted injection 0",
            )
        if workload:
            net = folder / "array.spice"
            net.write_text(net.read_text().replace(" va 0 rst rstb", " vb injection rst rstb"))
        else:
            deck = deck.replace(" vbias_arr vshil rst rstb", " vbias injection rst rstb")
            deck = replace_line(deck, "Vsh0", "")
        va = vb
        cells = replace_line(
            cells,
            "Xshil",
            f"Xinject vshil tail sky130_fd_pr__cap_mim_m3_1 w=2 l={args.cap_length}",
        )
    if args.swap:
        source = "refp refn refqp refqn" if workload else "o0_ip o0_in o0_qp o0_qn"
        ip, inn, qp, qn = source.split()
        deck = deck.replace(f"Xps {source} ", f"Xps {qp} {qn} {ip} {inn} ")
    cells = replace_line(
        cells,
        "Xtail",
        next(line for line in cells.splitlines() if line.startswith("Xtail ")).replace(
            "vbias vss vss", "vbias tail_src vss"
        )
        + "\nVprobe tail_src vss 0",
    )
    (folder / "cells.spice").write_text(cells)
    measurements = []
    for label, lo, hi in windows:
        for name, expression in (
            (f"bias_{label}", f"v({vb})"),
            (f"arraybias_{label}", f"v({va})"),
        ):
            measurements.append(f"meas tran {name} avg {expression} from={lo} to={hi}")
        for device in (ring, "xref"):
            total = " + ".join(f"v.{device}.xst{i}.vprobe#branch" for i in range(1, 5))
            measurements += [
                f"let branch_sum = {total}",
                f"meas tran {device}_{label} avg branch_sum from={lo} to={hi}",
            ]
    if args.mode == "ac":
        _, lo, hi = windows[-1]
        measurements += [
            f"meas tran driver_low min v(injection) from={lo} to={hi}",
            f"meas tran driver_high max v(injection) from={lo} to={hi}",
        ]
    reference = "v(refp,refn)" if workload else "v(o0_ip,o0_in)"
    drive = "v(injection)" if args.mode == "ac" else f"v({va})"
    cap_probe = " i(Vcap)" if args.mode == "ac" else ""
    measurements.extend(
        [
            "set wr_singlescale",
            f"wrdata ps_wave.dat {reference} {drive} i(Vdd){cap_probe}",
        ]
    )
    if args.clocked_io:
        measurements.append("wrdata xor_io.dat v(sampleclk) v(xorbit)")
    deck = re.sub(
        r"(?m)^(\s*)run\s*$",
        lambda m: m.group(0) + "\n" + "\n".join(measurements),
        deck,
        count=1,
    )
    if args.extra_settle_ns:
        deck = xor_clocked.add_settle_time(deck, args.extra_settle_ns)
    (folder / "bench.spice").write_text(deck)
    return workload, ring


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--reverse", action="store_true", help="present XOR inputs in reverse order")
    p.add_argument(
        "--clocked-io",
        action="store_true",
        help="use transistor XOR input mux and output DFF, and require every settled sample",
    )
    p.add_argument(
        "--isolate-inputs",
        action="store_true",
        help="drive the two physical input muxes from a dedicated reference I buffer",
    )
    p.add_argument(
        "--extra-settle-ns",
        type=int,
        default=0,
        help="extend each XOR full-injection plateau before its 320 ns measurement window",
    )
    p.add_argument("--task", choices=["xor", "cut"], required=True)
    p.add_argument("--temp", type=float, default=27)
    p.add_argument("--enable", type=int, choices=[0, 1], default=1)
    p.add_argument(
        "--swap",
        action="store_true",
        help="exchange SHIL I and Q detectors (180 degrees at 2f)",
    )
    p.add_argument(
        "--cross-output",
        action="store_true",
        help="cross XOR differential output port wires",
    )
    p.add_argument(
        "--boost",
        action="store_true",
        help="two physical inverters buffer the AC driver fanout",
    )
    p.add_argument("--mode", choices=["steer", "ac"], default="steer")
    p.add_argument(
        "--cap-length",
        type=float,
        default=3,
        help="MIM length in micrometers (width 2)",
    )
    p.add_argument(
        "--coupler-scale",
        type=float,
        default=1.0,
        help="common coupler tail width multiplier, including off banks",
    )
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--pdk-root", type=Path, default=PDK)
    args = p.parse_args()
    if args.boost and args.mode != "ac":
        p.error("--boost requires AC drive")
    if args.extra_settle_ns < 0 or (args.extra_settle_ns and args.task != "xor"):
        p.error("extra settling time must be nonnegative and applies to XOR")
    if args.isolate_inputs and not args.clocked_io:
        p.error("--isolate-inputs requires --clocked-io")
    if (args.reverse or args.clocked_io) and args.task != "xor":
        p.error("these I/O options apply to XOR")
    if args.cross_output and args.task != "xor":
        p.error("--cross-output is an XOR port wiring option")
    if not math.isfinite(args.coupler_scale) or args.coupler_scale <= 0:
        p.error("coupler scale must be positive and finite")
    if not math.isfinite(args.temp):
        p.error("temperature must be finite")
    if not math.isfinite(args.cap_length) or args.cap_length <= 0:
        p.error("cap length must be positive")
    library = (args.pdk_root.expanduser() / "sky130A/libs.tech/ngspice/sky130.lib.spice").resolve(
        strict=True
    )
    args.out.mkdir(parents=True, exist_ok=True)
    folder = Path(
        tempfile.mkdtemp(prefix=f"{args.task}-{args.temp:g}C-e{args.enable}-", dir=args.out)
    ).resolve()
    workload, ring = task_deck(folder, args, library)
    shutil.copyfile(SPICE / "physical_shil.spice", folder / "physical_shil.spice")
    (folder / ".spiceinit").write_text(INIT)
    with (folder / "log").open("w") as f:
        process = subprocess.run(
            ["ngspice", "-b", "bench.spice"],
            cwd=folder,
            stdout=f,
            stderr=subprocess.STDOUT,
            check=False,
        )
    return summarize(folder, args, workload, ring, process.returncode, require_wave=True)


def summarize(
    folder: Path,
    args: argparse.Namespace,
    workload: Workload | None,
    ring: str,
    rc: int,
    *,
    require_wave: bool = False,
) -> int:
    log = (folder / "log").read_text()
    if re.search(r"(?im)^\s*(?:fatal|error)[: ]|simulation\(s\) aborted", log):
        raise RuntimeError(f"Simulator error: {folder}/log")
    scalars = parse_scalars(log)
    # ngspice MEAS AVG appends FROM and TO. Include those values as well.
    for k, v in re.findall(r"(?im)^\s*(\w+)\s*=\s*([-+\de.]+)\s+(?:from|at)\s*=", log):
        scalars[k] = float(v)
    data: dict[str, object] = {
        "task": args.task,
        "temp_C": args.temp,
        "enable": args.enable,
    }
    data.update(
        mode=args.mode,
        boosted=args.boost,
        coupler_tail_scale=args.coupler_scale,
        swap=args.swap,
        crossed_output=args.cross_output,
        cap_length_um=args.cap_length if args.mode == "ac" else None,
    )
    if args.mode == "ac":
        data.update({k: scalars[k] for k in ("driver_low", "driver_high")})
    for name in ("bias", "arraybias", ring, "xref"):
        for phase in ("pre", "post"):
            data[f"{name}_{phase}"] = scalars[f"{name}_{phase}"]
    if workload:
        if rc:
            raise RuntimeError(f"Simulator exit {rc}: {folder}")
        rows = [tuple(map(float, line.split())) for line in (folder / "wave.txt").read_text().splitlines()]
        a, cue, weights, edges, optimum = workload
        metrics = tile.score(folder, a, rows, cue, weights, edges, optimum)
        for k in (
            "relative_score",
            "ring0_locked",
            "write_ok",
            "relative_accepted",
            "ref_MHz",
            "mean_power_uW",
            "full_pJ",
        ):
            data[k] = metrics[k]
        accepted = bool(metrics["relative_accepted"])
    else:
        data.update(
            {
                k: scalars[k]
                for k in (
                    "sign_pass",
                    "corr_pass",
                    "swing_pass",
                    *(f"f_ref_{i}" for i in range(4)),
                    *(f"f_out_{i}" for i in range(4)),
                    *(f"m{i}" for i in range(4)),
                    *(f"corr_{i}" for i in range(4)),
                    *(f"p{i}_uw" for i in range(4)),
                )
            }
        )
        accepted = data["corr_pass"] == 4
        if rc != (0 if accepted else 1):
            raise RuntimeError(f"Unexpected simulator exit: {folder}")
    waveform = folder / "ps_wave.dat"
    if require_wave or waveform.is_file():
        rows = [tuple(map(float, line.split())) for line in waveform.read_text().splitlines()]
        lo, hi = (1.4e-6, 1.8e-6) if workload else (560e-9, 880e-9)
        if not workload:
            lo += args.extra_settle_ns * 1e-9
            hi += args.extra_settle_ns * 1e-9
        late = tile.window(rows, lo, hi)
        data["wave_ref_MHz"] = tile.frequency(late, 1)
        mid = tile.average(late, lambda r: r[2])
        centered = [(r[0], r[2] - mid) for r in late]
        # Crossing count alone is ill-conditioned with disabled-driver noise.
        swing = max(r[2] for r in late) - min(r[2] for r in late)
        data["drive_pp_V"] = swing
        data["wave_drive_MHz"] = tile.frequency(centered, 1) if args.enable and swing > 1e-3 else None
        if args.mode == "ac" and len(late[0]) >= 5:
            crossings = rising_edges(late, 1)
            if len(crossings) >= 2:
                periodic = tile.window(late, crossings[0], crossings[-1])
                data["injection_avg_uA"] = 1e6 * tile.average(periodic, lambda r: r[4])
                data["injection_rms_uA"] = 1e6 * math.sqrt(tile.average(periodic, lambda r: r[4] ** 2))
                data["injection_measured_cycles"] = len(crossings) - 1
        data["whole_attempt_pJ"] = -1.8e12 * tile.average(rows, lambda r: r[3]) * (rows[-1][0] - rows[0][0])
    data["extra_settle_ns"] = args.extra_settle_ns
    data["reverse"] = args.reverse
    data["isolated_inputs"] = args.isolate_inputs
    if args.clocked_io:
        dff = xor_clocked.samples(
            folder / "xor_io.dat",
            [scalars[f"f_ref_{i}"] for i in range(4)],
            args.extra_settle_ns,
        )
        data["dff"] = dff
        accepted = accepted and all(r["passed"] for r in dff)
    data["accepted"] = accepted
    (folder / "result.json").write_text(json.dumps(data, indent=2, allow_nan=False) + "\n")
    print(folder, json.dumps(data))
    return 0 if accepted else 1


if __name__ == "__main__":
    raise SystemExit(main())
