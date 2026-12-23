"""Price the digital calculation separately. Input slots and the 25 MHz clock are supplied."""

import argparse
import json
import math
import os
import shutil
from pathlib import Path
from statistics import fmean

from clock_layout import MAGIC, run
from run_sky130 import (
    PDK,
    SPICE,
    TECH,
    Row,
    Rows,
    average,
    rising_edges,
    simulate,
    window,
)
from timing import DRIFTS, pulse_train
from tracking import grid, predict, stream

BITS = 11
TICKS = [16 + j * 40 for j in range(72)]


def extract(out: Path, hd: Path, types: list[str]) -> dict[str, str]:
    """Extract standard cells from the same GDS for the calculator and the pulse interface."""
    out.mkdir(parents=True, exist_ok=True)
    (out / "extract.tcl").write_text(f"""crashbackups stop
gds read {{{hd / 'gds/sky130_fd_sc_hd.gds'}}}
ext2spice lvs
ext2spice hierarchy off
ext2spice subcircuit top on
ext2spice cthresh 0
foreach name {{{' '.join(sorted(types))}}} {{
    load $name
    select top cell
    expand
    extract all
    ext2spice -o $name.spice
}}
feedback save errors.txt
quit -noprompt
""")
    run(out, "magic.log", *MAGIC, "extract.tcl")
    if (out / "errors.txt").read_text().strip():
        raise RuntimeError("check extraction warnings")
    definitions = {}
    for kind in types:
        raw = (out / f"{kind}.spice").read_text()
        definitions[kind] = raw[raw.index(".subckt"):].strip()
    return definitions


def connect(instance: str, definition: str, signals: dict[str, str]) -> str:
    """Use the extracted pin order. Supply, well and substrate connections are explicit."""
    _, kind, *pins = definition.splitlines()[0].split()
    wires = dict(signals, VPWR="dd", VPB="dd", VGND="0", VNB="0")
    if sorted(wires) != sorted(pins):
        raise ValueError(f"pin mismatch in {kind}")
    return " ".join([instance, *(wires[k] for k in pins), kind])


def map_core(out: Path, hd: Path, rtl: Path | None = None) -> str:
    """Map the tested RTL to standard cells. Extract each cell, leaving intercell wires ideal."""
    out.mkdir(parents=True, exist_ok=True)
    # Use one top-level name to keep the connection check identical across modules.
    if rtl is None:
        settings = f"chparam -set SHIFT 2 -set W {BITS} tracker"
    else:
        settings = "" if rtl.stem == "tracker" else f"rename {rtl.stem} tracker"
    shutil.copy(rtl or SPICE.parent / "sim/tracker.sv", out / "tracker.sv")
    shutil.copy(hd / "lib/sky130_fd_sc_hd__tt_025C_1v80.lib", out / "hd.lib")
    (out / "map.ys").write_text(f"""read_verilog -sv tracker.sv
{settings}
synth -top tracker -noabc
dfflibmap -liberty hd.lib
abc -liberty hd.lib
clean
stat -liberty hd.lib
write_json small.json
write_verilog -noattr small.v
""")
    run(out, "yosys.log", os.environ.get("YOSYS", "yosys"), "-s", "map.ys")
    core = json.loads((out / "small.json").read_text())["modules"]["tracker"]
    gates = core["cells"].values()
    types = list(dict.fromkeys(g["type"] for g in gates))
    definitions = extract(out, hd, types)
    names = {bit: pin + (str(j) if len(p["bits"]) > 1 else "")
             for pin, p in core["ports"].items() for j, bit in enumerate(p["bits"])}
    lines = []
    fingers = 0
    for i, gate in enumerate(gates):
        kind = gate["type"]
        wires = {k: names.get(v, f"w{v}") for k, (v,) in gate["connections"].items()}
        fingers += definitions[kind].count("\nX")
        lines.append(connect(f"X{i}", definitions[kind], wires))
    print(f"{len(lines)} gates, {len(types)} types, {fingers} MOS fingers", flush=True)
    return "\n".join([*definitions.values(), *lines])


def bench(circuit: str, seed: int | None, drift: float, step: float) -> tuple[str, list[int]]:
    library = (TECH / "ngspice/sky130.lib.spice").resolve(strict=True)
    obs = grid(stream(seed, drift)[1], 32)

    def code(phase: float) -> int:
        return round(phase * 32 / math.tau) % 32

    codes = [code(t) for t in obs]
    codes.extend([codes[-1]] * 8)
    data = {"first": [1] + [0]*71, "valid": [1]*64 + [0]*8}
    for j in range(5):
        data[f"sample{j}"] = [(z >> j) & 1 for z in codes]
    drives = []
    for pin, states in data.items():
        waveform = "0 0"
        prev = 0
        for t, v in zip(TICKS, states, strict=True):
            if v != prev:
                waveform += f" {t-10.25}n {prev*1.8} {t-9.75}n {v*1.8}"
            prev = v
        drives.append(f"V{pin} {pin} 0 PWL({waveform})" if "n" in waveform else f"V{pin} {pin} 0 0")
    inputs = " ".join(f"v({s}) i(V{s})" for s in ["dd", "clk", *data])
    outputs = " ".join(f"v(prediction{j})" for j in range(5))
    deck = f"""Digital tracker, 5 bit phase observation and reported slot. No time conversion.
.lib "{library}" tt
.option scale=1u seed=1 reltol=0.0001 vntol=1e-6 abstol=1e-13
.temp 27
{circuit}
Vdd dd 0 PWL(0 0 5n 1.8)
Vclk clk 0 {pulse_train(TICKS)}
{chr(10).join(drives)}
.save {inputs} {outputs}
.tran {step}n 2880n
.control
run
set wr_singlescale
set numdgt=12
wrdata wave.txt {inputs} {outputs}
quit
.endc
.end
"""
    return deck, [code(t) for t in grid(predict("rate", .25, obs, extra=8, bits=BITS), 32)]


def power(rows: Rows, expected: list[int]) -> list[float]:
    """Energy per 40 ns slot in pJ. Check all five bits throughout the final 14 ns."""
    if not rows or len(rows[0]) != 24 or abs(rows[-1][0]*1e9 - 2880) > .001:
        raise ValueError("incomplete trace")
    for t, edge in zip(TICKS, rising_edges(rows, 3, .9), strict=True):
        if abs(edge*1e9 - t) > .001:
            raise ValueError("clock edge displaced")

    def supplied(r: Row) -> float:
        return -1e6 * sum(r[j]*r[j+1] for j in range(1, 19, 2))

    energy = []
    for k, (t, want) in enumerate(zip(TICKS, expected, strict=True)):
        part = window(rows, (t-16)*1e-9, min((t+24)*1e-9, rows[-1][0]))
        for r in part:
            if r[0]*1e9 >= t+10 and any(
                    v < 1.44 if (want >> j) & 1 else v > .36 for j, v in enumerate(r[-5:])):
                raise ValueError(f"wrong or weak output at slot {k}, {r[0]*1e9:.3f} ns")
        energy.append(average(part, supplied)*.04)
    return energy


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--hd", type=Path, default=PDK / "sky130A/libs.ref/sky130_fd_sc_hd")
    args = parser.parse_args()
    circuit = map_core(args.out / "core", args.hd.resolve())
    jobs = [(1000, d, .25) for d in DRIFTS] + [(None, 0., .25), (1000, -.02, .125)]
    for i, (seed, drift, step) in enumerate(jobs):
        folder = args.out / f"run-{i}"
        deck, expected = bench(circuit, seed, drift, step)
        energies = power(simulate(folder, deck), expected)
        # Slot 63 already forecasts tick 1. Seven further updates reach tick 8.
        # Slot 71 tests one more missing-input update at no change to the earlier outputs.
        record = dict(seed=seed, drift=drift, step=step, slots=expected, pj=energies)
        (folder / "result.json").write_text(json.dumps(record, indent=2) + "\n")
        print(f"{i}: {len(energies)} slots verified, pJ first {energies[0]:.3f}, "
              f"driven {fmean(energies[1:64]):.3f}, silent {fmean(energies[64:]):.3f}, "
              f"through tick 8 {sum(energies[:71]):.3f}", flush=True)


if __name__ == "__main__":
    main()
