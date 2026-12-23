# The 4×4 chip cannot yet run the experiment through its pins

Keep this candidate for diagnosis. Do not submit it for fabrication. The [frozen specification](../GATE1_SPEC.md) defines the target. The smaller XOR core and `kuramoto_tile4x4_core_wip.gds` are different designs.

## What the wires say

Read [the schematic](ref_kuramoto_chip4x4_top_lvs.spice). Instances `XQ00` through `XQ11` receive the same reset references. Inside each group, `X00`, `X10`, `X01` and `X11` also share them. The [recall circuit](../../spice/run_tile4x4.py) swaps the reference wires separately for each input pixel. Changing which rings attract each other cannot program those reset wires.

The most useful next hardware test is to write two different inputs using only the external pins, then read each back before the rings interact. A possible revision uses 16 spare configuration bits and 16 polarity selectors. It needs a new specification and loading measurements.

## What the archived tests covered

[The 46 records](parallel.csv) come from the December 8 `gate7_pvt_v2.csv` and `gate7_mm20_v2.csv` runs. Only paths and run times were dropped. Each row records parallel samples for a graph partitioning task (Max-Cut). The separate four-row voltage file repeats conditions already in the first file.

| Filter, applied cumulatively | Process, voltage and temperature | Device mismatch |
|---|---:|---:|
| Saved cases, counting both specified inputs | 26/54 | 20/40 |
| Original `accepted` column | 12 | 11 |
| Also meets recorded voltage limits | 10 | 11 |
| Also uses a setting the common trim can express | 7 | 8 |
| Demonstrates the required serial readout | 0 | 0 |

The old acceptance expression omitted `v_ok`. Two accepted runs reached 2.004 V rounded, above the project's 1.95 V ceiling. The test split trim `k` into ⌈k/2⌉ and ⌊k/2⌋. In the schematic `XXTRIMI` and `XXTRIMQ` both use `cfg_84` through `cfg_87`, so odd values cannot be reproduced. Even values require programming `k/2`. The filters only rule cases out.

At the specified 10 MHz, shifting ten 16-bit words alone takes 16 μs. There are no measured serial words in these rows. The 1.8 μs picture runs are a separate experiment.

## Repeat the wiring check

Run `python layout/check_top.py` from the project root. We used Magic 8.3.710 and Netgen 1.5.335. The script looks for the SKY130A models under `$PDK_ROOT/sky130A` or `~/.volare/sky130A`. Logs go in the printed directory. A zero exit requires clean geometry, no reported port short and two unique matches.

| December 13 readback | Observation |
|---|---|
| Magic full geometry rules | 0 violations. Magic also reported a short between `vssd` and `vssa`. |
| Compare the design block by block | 241 extracted nets versus 248 expected |
| Compare after removing block boundaries | 2,524 versus 2,531 nets and 6,578 versus 6,612 devices after merging |

The [router’s 12 unresolved names](opens.txt) are leads. Their correspondence to the differences above is unknown. This check covers neither the second rule deck nor antenna, density or foundry checks.

Saved from the `swarm_w6/w6b` output. The GDS SHA-256 begins `a1e6eddf227239a6` and the reference begins `24c1bfc620e8e9da`.
