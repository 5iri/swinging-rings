"""Replay 18 phase correlations and six clocked horizontal-stripe circuits."""

import argparse
import json
from pathlib import Path

import run_tile4x4 as tile


def summarize(result: tile.Metrics) -> tile.Metrics:
    row = {
        "seed": result["cue_seed"], "picture": result["pattern"],
        "target": result["templates"][result["pattern"]], "cue": result["cue"],
        "edges": result["active_edges"], "output": result["relative_bits"],
        "written": result["write_ok"], "locked": result["ring0_locked"],
        "pJ": round(result["full_pJ"], 3),
    }
    if "clocked" in result:
        row["reads"] = result["clocked"]["sample_words"]
        row["covered"] = result["clocked"]["clock_window_covered"]
    return row


def save(records: list[tile.Metrics], path: Path) -> None:
    data = ",\n".join(json.dumps(row) for row in records)
    path.write_text(f"const trials = [\n{data}\n];\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    records = []
    for seed in (13, 55, 53):
        for pattern, clocked in [(0, False), (1, False), (2, False), (1, True)]:
            for positive_only in [False, True]:
                argv = [
                    "--out", str(args.out), "--task", "recall", "--templates", *tile.PICTURES,
                    "--pattern", str(pattern), "--cue-seed", str(seed), "--flips", "2",
                    "--offset", "0.065", "--amplitude", "0.17",
                ]
                if positive_only:
                    argv.append("--positive-only")
                if clocked:
                    argv.append("--clocked")
                folder, result = tile.run(argv)
                records.append(summarize(result))
                print(f"{len(records)}/24  {result['relative_score']}/16 pixels  {folder}", flush=True)
    save(records, args.out / "recall_runs.js")


if __name__ == "__main__":
    main()
