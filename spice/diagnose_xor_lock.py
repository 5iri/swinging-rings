"""Measure loaded oscillator frequencies and stage-4 tail currents on input 00."""

import argparse
import csv
import math
import re
import sys
import tempfile
from operator import itemgetter
from pathlib import Path

from run_sky130 import (
    INIT,
    PDK,
    SPICE,
    Rows,
    average,
    execute,
    rising_edges,
    waveform,
    window,
)


def summarize(samples: Rows) -> list[float]:
    """Read just the requested window, with interpolation at both limits."""
    rows = window(samples, 1.5e-6, 1.95e-6)
    edges = [rising_edges(rows, i) for i in (1, 2, 3)]
    freqs = [(len(ts) - 1) * 1e-6 / (ts[-1] - ts[0]) if len(ts) >= 2 else math.nan for ts in edges]
    currents = [average(rows, itemgetter(i)) * 1e6 for i in (4, 5, 6)]
    ref = average(rows, lambda r: r[1] ** 2)
    out = average(rows, lambda r: r[3] ** 2)
    corr = average(rows, lambda r: r[1] * r[3]) / math.sqrt(ref * out)
    return [*freqs, *currents, corr, out]


def run_case(library: Path, args: argparse.Namespace, vk: float, shil: int) -> list[float]:
    folder = Path(
        tempfile.mkdtemp(
            dir=args.out,
            prefix=f"lock-{args.temp:g}C-{args.vbias:g}V-k{vk:g}-shil{shil}-",
        )
    ).resolve()
    deck = (SPICE / "tb_xor_9osc.spice").read_text()
    # Keep precisely the original 00 chip. The other copies have independent supplies.
    deck = deck.split(".tran ", 1)[0]
    deck = re.sub(
        r"^(?:Vdd|Xchip)(?:01|10|11)\b.*$|^\.ic v\(xchip(?:01|10|11).*?$",
        "",
        deck,
        flags=re.M,
    )
    deck = deck.replace("use_shil=1\n", f"use_shil={shil}\n")
    for source, voltage in (("Vbias", args.vbias), ("Vkbias", vk)):
        deck, count = re.subn(rf"^({source}\s+\S+\s+0)\s+\S+$", rf"\g<1> {voltage}", deck, flags=re.M)
        if count != 1:
            raise ValueError(f"expected one {source} voltage source")
    deck = deck.replace(
        '.include "models_bsim3.spice"',
        f'.lib "{library}" tt\n.option scale=1u\n.param buf_input_scale=0.55\n.temp {args.temp}',
    )
    if deck.count(".param shil_offset=0") != 1:
        raise ValueError("missing XOR SHIL offset parameter")
    deck = deck.replace(".param shil_offset=0", f".param shil_offset={args.shil_offset}")
    cells = (SPICE / "cells.spice").read_text()
    tail = "Xtail tail vbias"
    if cells.count(tail) != 1:
        raise ValueError("could not identify delay-cell tail transistor")
    (folder / "cells.spice").write_text(
        cells.replace(tail, "Vsense tail tail_probe 0\nXtail tail_probe vbias")
    )
    currents = " ".join(f"i(v.xchip00.{osc}.xst4.vsense)" for osc in ("xref", "xo3", "xo8"))
    deck += f""".tran 0.5n 2u uic
.control
run
set wr_singlescale
wrdata wave.txt v(ref00_p,ref00_n) v(xchip00.o3_ip,xchip00.o3_in) v(out00_p,out00_n) {currents}
quit
.endc
.end
"""
    (folder / "bench.spice").write_text(deck)
    (folder / ".spiceinit").write_text(INIT)
    samples = waveform(folder, execute(folder))
    return [args.temp, args.vbias, vk, shil, args.shil_offset, *summarize(samples)]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--temp", type=float, required=True)
    parser.add_argument("--vbias", type=float, default=0.72)
    parser.add_argument("--vk", type=float, default=0.72)
    parser.add_argument(
        "--shil-offset",
        type=float,
        default=0,
        help="array-only gate offset in volts at full SHIL drive",
    )
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--pdk-root", type=Path, default=PDK)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    library = (args.pdk_root.expanduser() / "sky130A/libs.tech/ngspice/sky130.lib.spice").resolve(
        strict=True
    )
    header = "temp_C vbias_V vk_V shil shil_offset_V ref_MHz hidden3_MHz out_MHz ref_tail_uA hidden3_tail_uA out_tail_uA corr out_mean_square_V2".split()
    writer = csv.writer(sys.stdout)
    writer.writerow(header)
    for vk, shil in ((0, 0), (args.vk, 0), (args.vk, 1)):
        writer.writerow(run_case(library, args, vk, shil))
        sys.stdout.flush()


if __name__ == "__main__":
    main()
