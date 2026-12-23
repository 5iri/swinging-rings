# Follow a 6 through four layers

[Watch 42 seconds](kuramoto_flow.mp4) or [stop before the last move](../inference.html#four). The dots replay the first stack for test signal 2. All five stacks contribute to the guess. The numbered route belongs to a separately trained model that moves in steps.

## What does one circuit look like?

1. [One delay stage](spice_transistor_layout.png) shows three sets of [SKY130 layers](https://skywater-pdk.readthedocs.io/en/main/rules/layers.html) from [the layout](../layout/diff_delay_cell.gds). The 27 gate crossings include devices split into parallel strips and inactive edge devices.
2. [The XOR connections](xor_circuit_schematic.png) come from [the simulation](../spice/tb_xor_9osc.spice). Seven rings and two ideal signals account for the nine positions in its filename. The diagram leaves out the shared timing drive, reset and bias.
3. [The waves](spice_xor_waveforms.png) show four copies, each holding one input pair. All four passed at 27 °C. The [layout test](../layout/gds_core_verification.md) changes the inputs on one circuit. In the forward direction, [the strict test](../layout/tapeout_swarm_master_report.md#does-a-match-mean-it-computes) passed 0/4 at the default biases and 2/4 with Knob-5. Both runs included wiring capacitance.

Supply power includes only the 1.8 V rail of that copy. The plot scores the waves after subtracting their means, from 420 to 680 ns. The simulator also checks the uncentered values. Both checks must pass.

## Recreate the figures from the project root

The scripts use Pycairo. The movie also needs NumPy and FFmpeg. The layout needs KLayout. The last two commands use ngspice 47 with SKY130A.

```sh
python visuals/render_flow_video.py
python visuals/render_spice_layout.py
python visuals/render_circuit_diagram.py
python spice/run_sky130.py --bench xor_9osc --out .local/xor
python visuals/render_spice_waves.py .local/xor/xor_9osc-*/waveforms.txt
```
