# Eight ticks in silence

[Take charge off the orange plate](../../vision.html#memory). The input has already stopped, yet the clock slows down. The layout uses the original [four-stage ring](../diff_ring_osc4_core.gds).

The diagram and measurements below use the [original clock experiment](../../.local/speed-evidence.zip). The [current drawing](build.tcl) moves a contact by 0.30 µm and widens the marking around a resistor. [Compare the two drawings](#what-changed-in-the-new-drawing) before repeating the tests.

## Where does the speed live?

The clock starts at 40 ns per tick. After 32 intervals it speeds up, stays steady or slows down. After 64 pulses the input stays low. We measure the next eight rising edges.

| Clean input | Mean plate voltage in the gap | Ring period | Fixed period | Error at tick 8 |
|---|---:|---:|---:|---:|
| 39.2 ns | 701.47 mV | 39.219 ns | 39.996 ns | +0.189 ns |
| 40.0 ns | 699.72 mV | 40.018 ns | 39.996 ns | +0.178 ns |
| 40.8 ns | 698.02 mV | 40.819 ns | 39.996 ns | +0.168 ns |

Period is the time from tick one to eight divided by seven. The last column is for the learning ring. Positive means late.

The [memory diagram](../../vision.html#memory) and the table above both show the **average voltage during the gap** (`plate_mv`). With charge removed on the fast input, that average was 698.2436 mV. The voltage at the last falling edge was 700.5433 mV (`before_mv`), before we removed charge.

Each input samples a sloping copy of the output. A late ring gains charge and speeds up. An early ring loses charge. A second path gives the ring a short push. When the pulses stop, a switch opens. A 28 × 28 µm capacitor holds the speed setting. See [the circuit](../../spice/speed_memory.spice) and [the layout](cell.png).

This is a clock that corrects its timing by feedback (a phase-locked loop). [Gao et al.](https://ris.utwente.nl/ws/portalfiles/portal/5486582/Gao_IEEE_feb_2009_A_2.2GHz_7.6mW_Sub-Sampling.pdf) describe sampling an oscillator with a reference. Keeping time when the reference goes away is called holdover. [The AD9518 data sheet, page 31](https://www.analog.com/media/en/technical-documentation/data-sheets/ad9518-1.pdf#page=31) explains how leakage limits it.

## What proves it?

1. **Freeze the voltage.** With the plate forced to 699.73 mV, the same layout gives 40.005 and 40.011 ns after fast and slow inputs.
2. **Change only the charge.** Remove 5.8 femtocoulombs after the fast clock stops. The period moves from 39.22 to 40.73 ns. Add that much after the slow clock stops and 40.82 becomes 39.30 ns. The histories match until intervention. The plot uses a zero-current control with the same time points. Scheduling those points alone shifted the fast clock’s eighth tick by 0.01837 ns (0.18865 to 0.20702 ns late).
3. **Teach the same ring again.** Without resetting between gaps we measured 39.219, 40.820 and 39.219 ns. We also reversed the order. All six clean gaps ended within 0.21 ns. With one noisy sequence in both orders, all six missed by over 1 ns.

## What does it cost?

| Mean over the three clean clocks at 1.8 V and 27 °C | Fixed | Learning |
|---|---:|---:|
| Layout bounding box | 1,387 µm² | 2,475 µm² |
| Transistor fingers, including 32 tied dummies | 115 | 129 |
| Resistor strips and capacitors | 0 and 0 | 12 and 3 |
| Before the first input | 13.24 pJ | 23.20 pJ |
| During 64 pulses | 99.37 pJ | 126.30 pJ |
| During the 320 ns gap | 12.29 pJ | 13.52 pJ |
| Total | 124.91 pJ | 163.03 pJ |

**Learning added 38.12 pJ. Only 1.23 pJ came during the gap.** The extra cost during observation was about 0.42 pJ per pulse. The 48 noisy inputs averaged 125.57 and 163.52 pJ.

The big plate ends with about **0.39 pJ** stored. The sampling circuitry drew 18.15 pJ from the supply and the reset pin supplied 7.49 pJ. The external sources already include the energy that reached the plate. In ten repeats, adding ideal current meters changed total energy by at most 0.039 pJ and moved a gap edge by at most 0.060 ns.

We integrate net power at the supply, input and reset or bias pins. Both rings use the same receiver and drive 5 fF. The fixed ring gets ideal 0.6969 V and 0.67 V sources tuned on a steady clock. We omit reference generators, external drivers, reset sequencing and diagnostic charge injections.

<details>
<summary>Why did moving one wire change the time?</summary>

I tried packing the same circuit into less space. The new wire to the storage plate ran beside a delayed copy of the input. On the steady clock, tick eight went from 0.20 ns late to 0.84 ns early.

The two wires act as a tiny capacitor. Their coupling had risen from 0.82 to 1.37 femtofarads. To isolate the effect, I moved the difference to ground on both wires in the simulation. Each wire kept the same total capacitance. Tick eight moved 0.91 ns later.

I then drew a shorter route out of the top of the plate. The layout passed the local checks. Its coupling was 0.79 femtofarads and tick eight moved 0.95 ns later. All three clean final ticks landed within 0.11 ns. The cell took 2,210 µm². This comparison uses the experimental faster startup circuit throughout.

</details>

## When does it fail?

- **A bad last pulse.** Moving just the last input 0.78125 ns early moves tick eight 1.78 ns earlier. Moving it that far late shifts the answer 0.76 ns later. We tried a late pulse at each of 64 positions. For pulses older than 16 every shift was below 0.008 ns.
- **A moving supply.** After the steady input stopped, dropping 1.800 V to 1.782 V over 2 ns shifted the plate by only 0.08 mV. Tick eight went from 0.19 to 2.87 ns late.
- **Device variation.** In a separate test with 64 simulated copies of the ring, 58 kept all eight ticks within 1 ns without a gate.
- **A long gap.** Tighter tolerances kept the three clean eighth ticks within 0.25 ns. At 256 ticks, changing solver settings reversed the sign of the steady clock’s final error.

### Can the next circuit count the ticks?

We tested 90 combinations of transistor model, temperature, supply and clock speed at a 125 ps maximum step. Each 40 ns window must contain one rising edge and reach both low and high levels.

| Output | Eight usable ticks | All eight within 1 ns |
|---|---:|---:|
| Ring alone | 90/90 | 54/90 |
| First receiver (startup gate) | 89/90 | 48/90 |
| Receiver with latch (`--gate`) | 90/90 | 49/90 |

The latch waits for the ring to go low before it lets a pulse through. It kept the count right in this test. These counts cannot predict manufacturing yield.

### How much does the simulation step matter?

Only four of the 90 environmental cases were in the first test. Those 11 repeats (`fine-000` through `fine-010`) moved the 88 gap edges by at most 0.084 ns when we halved the maximum step. **Two additional cold cases moved by several nanoseconds.** Both used the FS transistor model at −40 °C and 1.89 V. Here is the signed error at tick eight without the gate. Negative means early.

| Input | 125 ps step | 62.5 ps | 31.25 ps | Shift on first halving |
|---|---:|---:|---:|---:|
| 39.2 ns (`corners-074`) | −1.58 ns | −5.20 ns | −7.99 ns | −3.62 ns |
| 40.8 ns (`corners-075`) | −2.66 ns | −9.42 ns | −12.18 ns | −6.76 ns |

With the first receiver, `corners-074` produced **nine ticks in eight windows** at 125 ps. The last two rose 281.26 and 319.20 ns into the gap, both in the last window. Both smaller steps gave eight ticks. With the latch at 125 ps we counted eight, but tick eight was 10.25 ns early. We have no reliable prediction of the physical pulse count there.

<details>
<summary>How can a good last tick hide a wrong speed?</summary>

On simulated device 130, the last driven tick was just 0.21 ns late. The ring then took 40.24 ns per turn instead of 40.8. Tick eight was 3.64 ns early. Blocking the short push for the last eight inputs while leaving the sampler on improved the period to 40.66 ns. Blocking both paths made the miss grow to 6.83 ns. All four versions share the first 22,119 points. Removing the push on the nominal device made the eighth tick slightly worse.

A separate calibration test used the voltage at the last falling edge (`before_mv`) to predict the period. Across 32 simulated copies, one shared scale gave a 1.10 ns root mean square error on the slow input. Anchoring the scale to one measured fast period per device cut that error to 0.019 ns. The ring itself needs no voltage reader.

</details>

<details>
<summary>What should the output do at power-on?</summary>

The ring needs to turn while the storage plate charges. In all 311 tests it produced six to twelve rising edges between power settling and the first input. A device counting every tick would start with the wrong count.

I tried three ways to keep the output quiet. Two gates remember that the first input has arrived. What happens next matters.

1. **Open the startup gate.** This cost 5.33 pJ on the three clean clocks. In 12 of 90 device and environment tests, a pulse started while the supply was rising and stayed high after power settled. Counting rising edges only after 5 ns would miss all twelve.
2. **Connect the output directly when the first input arrives.** This stayed quiet before the input on 20 tests, including the 12 failures. In 16 cases it opened over 1 ns into a pulse. One pulse lost 60% of its width.
3. **Wait for the ring to go low.** A [resettable latch](https://skywater-pdk.readthedocs.io/en/main/contents/libraries/sky130_fd_sc_hd/cells/dlrtn/README.html) releases the output while the ring is low. In the same 20 tests the first pulse kept 99.8% to 102.3% of its width. This uses 34 transistor fingers, six more than the first version. [Why the timing matters](https://www.cs.york.ac.uk/rts/docs/SIGDA-Compendium-1994-2004/papers/1998/aspdac98/pdffiles/05c_3.pdf#page=2).

We then tested the latch on all 311 inputs. It gave **zero ticks before the first input** and eight usable ticks in every gap. The first pulse could still be long. On simulated device 116, the internal voltage dipped just below the 0.90 V counting threshold for 0.78 ns. The output stayed high for 42.66 ns, spanning both internal highs.

</details>

<details>
<summary>Can we skip most of startup?</summary>

**Starting at the right voltage mattered more than waiting.** I gave the same 48 noisy clocks just their final 16 pulses. The original reset used four transistors to set the bias and five resistor strips. The simpler one uses one transistor and three strips. At release on the steady clock, the shorter start gave 724.1 mV and 699.9 mV respectively.

| Reset circuit | 330 ns start | 130 ns start |
|---|---:|---:|
| Original | 9 ticks in 48/48 · 72 pJ | 9 ticks in 48/48 · 57 pJ |
| Simpler | 8 ticks in 48/48 · 70 pJ | 8 ticks in 48/48 · 54 pJ |

Those 16 inputs already have the new speed. This test asks how quickly a cold clock can start. Only the longer experiment asks it to forget its old speed. Across the 90 device, temperature, voltage and speed combinations, this shorter experiment delivered eight usable ticks in 47 cases. Only 13 stayed within 1 ns. One produced just three ticks. The longer reset and input sequence remain the reference.

</details>

## What hardware does digital need?

Start with the [smallest pulse circuit](../../sim/coarse/tracker.sv). A 200 MHz counter divides each turn into 16 times. Store where the next pulse should arrive and how far that prediction moves each turn. If a pulse is early, shorten the period one step. If it is late, lengthen it. When the pulses stop, it keeps the last period.

We replayed one noisy start at three speeds. The ring powers up 320 ns sooner to charge its storage plate. We count energy from each circuit’s power-on to the end of the same 320 ns gap. The startup gate is the first receiver, the one that gave nine ticks in the cold test.

| Circuit | Mean energy | Spacing error | Worst of 24 ticks |
|---|---:|---:|---:|
| Ring | 163.66 pJ | 0.140 ns | 1.78 ns |
| Ring with startup gate | 169.07 pJ | 0.141 ns | 1.55 ns |
| Ring with latch | 169.07 pJ | 0.140 ns | 1.55 ns |
| Digital at 200 MHz | 499.09 pJ | 0.944 ns | 1.59 ns |

We measure rising edges at half supply. Spacing error measures how far the 21 intervals between successive ticks missed their target, using the root mean square. All four circuits in this table passed the 2 ns limit and missed the 1 ns limit at each speed. The three gaps share one noise pattern.

**Did the output gate improve the clock?** On this start the ring was early every time. The gate delayed the output by about a quarter of a nanosecond, making tick eight look better. For a separate diagnostic, subtract each circuit’s signed first-tick error on the clean steady input from its three noisy eighth ticks, then recompute the root mean square.

| Circuit | Clean first-tick error | Raw tick 8 | Adjusted tick 8 |
|---|---:|---:|---:|
| Ring | +0.049 ns | 1.545 ns | 1.593 ns |
| Ring with startup gate | +0.307 ns | 1.297 ns | 1.600 ns |
| Ring with latch | +0.285 ns | 1.308 ns | 1.590 ns |
| Digital at 200 MHz | −0.508 ns | 1.003 ns | 0.645 ns |

All three ring outputs are nearly tied after this adjustment. The 200 MHz clock improves because its clean first tick was early. The pass counts above use the raw times.

On all 48 noisy clocks the first receiver added 0.253 ns on average across 384 ticks. Six gaps moved inside 1 ns and three moved outside. That receiver kept all eight ticks within 1 ns on 18/48 clocks and within 2 ns on 37/48. Its mean energy was 168.87 pJ.

At 200 MHz the timer used 279.10 pJ, the clock input 1.59, the arithmetic 108.68 and the other circuitry and inputs 109.72. Even if the timer and clock input were free, 218.40 pJ would remain. On the clean, steady clock the arithmetic used only 44.38 pJ. Give that case the same free timer and the bill drops to **160.11 pJ**, below the cost of the first gated ring at **168.32 pJ**. The actual digital total was 438.30 pJ. Sharing a timer across many streams would still cost energy to distribute the signal.

The 150 digital cells occupy 1,526 µm² before placement and routing. The learning ring’s 2,475 µm² includes its wiring and the large metal plate. Both receivers sit outside that rectangle. We cannot infer a final area advantage from these figures.

<details>
<summary>How do we place ticks more precisely?</summary>

The [second tracker](../../sim/slot_tracker.sv) stores the time of the next pulse and the amount that prediction moves each turn. Its internal step is 40/1,024 ns. A [counter](../../spice/pulse_clock.py) uses both edges of a 400 MHz clock to visit 32 positions every 40 ns. Only one bit changes at a time ([Gray code](https://indico.cern.ch/event/1413681/contributions/5998160/attachments/2880630/5046557/2024.06.19-ASIC_design_challenges.pdf#page=6)).

Each input captures the position. Half a turn later the tracker updates. With no input the counter keeps triggering updates and the previous speed carries forward. There is no external signal announcing the gap. The output goes high for one position when the counter matches the prediction.

The 1.25 ns grid cannot make a 39.2 ns interval. It has to mix intervals such as 38.75 and 40 ns. We tested three versions on the same three noisy inputs. One uses only the direction of the timing error. The second uses its size too. The third uses three more bits of that same prediction to choose among eight delays inside each position.

| At 400 MHz | Direction only | Size and direction | With eight delays |
|---|---:|---:|---:|
| Mean energy | 995 pJ | 1,141 pJ | 1,178 pJ |
| All eight ticks within 1 ns | 2/3 | 2/3 | 3/3 |
| Spacing error | 0.494 ns | 0.494 ns | 0.138 ns |
| Clean first-tick error | +0.147 ns | +0.152 ns | +0.155 ns |
| Raw tick 8 | 0.835 ns | 0.831 ns | 0.672 ns |
| Adjusted tick 8 | 0.941 ns | 0.940 ns | 0.824 ns |

**The last two circuits made the same predictions.** They matched on all 192 input readings and 213 predicted positions. The spacing improved because the last circuit could place the pulse between positions. We used the same clean-delay adjustment as above. Only the raw times count toward a pass.

The middle design uses 160 standard cells for arithmetic and 49 for timing and pulses. We extracted each cell’s devices and internal capacitance. Wires between cells are ideal. We count the load on the clock pin and omit the external reference generator. [Sharing a counter](https://www.scitepress.org/PublishedPapers/2009/17686/17686.pdf#page=3) could change the cost per stream.

**Can we really choose among 256 times?** In a scan of all 256 positions at typical conditions (TT, 27 °C, 1.8 V), three requests for a later pulse moved it earlier. The largest reversal was **0.217 ns**.

We then tested four adjacent pairs spaced a quarter turn apart under four conditions. All eight pulses arrived in every test, but only **5 of 16** requests moved the pulse later. All four worked with fast transistors (FF), one with typical transistors (TT) and none in either slow test (SS). The worst reversal was **1.234 ns** at SS, 85 °C and 1.71 V. Halving the simulation step gave the same five successes and a worst reversal of 1.226 ns.

</details>

## What was checked?

The supply rises in 5 ns. Reset stays high for 330 ns more. Input pulses are 20 ns wide with 0.5 ns transitions. The 48 noisy clocks use 16 starts and noise sequences at each of three speeds. Timing noise has a standard deviation of 0.8 ns. We round inputs to 1/256 turn.

We time every rising edge from the midpoint of the last input fall. Each of the final 16 driven windows and eight 40 ns windows in silence must contain one rising edge and reach below 20% and above 80% of supply. The ring stays high for about two thirds of a turn. We compare rising edges only. The 1 ns margin is an example.

[Magic builds the layouts](build.tcl). A [fresh process](read.tcl) reopens the saved GDS files, checks geometry and extracts devices and wiring capacitance. [The verifier](../../spice/clock_layout.py) accounts for the 32 tied dummy warnings and checks Netgen’s device and value comparison. Moving the capacitor to a different node or halving one dimension each failed on a scratch copy.

The models omit distributed wire resistance and random transistor noise over time. The two internal voltage probes are unloaded. These are local simulations. There is no silicon measurement or fabrication sign-off.

## What changed in the new drawing?

A second program for checking geometry (KLayout) flagged three places on the learning ring that Magic had accepted. The two edits cleared those flags. The transistors stayed the same. The area grew from 2,475 to 2,491 µm².

**Without a gate, all 385 simulations stayed on the same side of the 1 ns limit.** At 125 ps, the same 54 of 90 environmental cases passed. Yet tick eight in `corners-074` went from 1.58 to 4.15 ns early.

**Changing the simulation step changed three decisions.** We repeated all 90 conditions on the new drawing without a gate at 62.5 ps. All still produced eight usable ticks. Two misses became passes and one pass became a miss, bringing the total to 55. In those three cases no edge moved by more than 0.05 ns.

The largest shift, **5.48 ns** at tick eight in `corners-075`, changed no verdict. The tick was already 4.87 ns early and moved to 10.35 ns early.

**With the first receiver**, both drawings gave eight usable ticks in 89/90 cases at 125 ps. The number within 1 ns rose from 48 to 49. Only `corners-060` changed sides. Its worst error fell from 1.004 to 0.974 ns.

**With the latch, an extra tick disappeared and then came back.** We repeated 20 of the 311 inputs. At 125 ps the original gave eight usable ticks in all 20, the revised drawing in 19. In the cold, fast case the revised output rose at 280.008 and 317.796 ns in the last window.

| Ticks in the gap for `corners-074` | 125 ps step | 62.5 ps | 31.25 ps |
|---|---:|---:|---:|
| First receiver, both drawings | 9 | 8 | 8 |
| Latch, original drawing | 8 | 8 | 9 |
| Latch, revised drawing | 9 | 8 | 9 |

A single repeat at 62.5 ps would have missed both latch failures. On the slower input (`corners-075`), both latched outputs gave eight ticks at every step, yet the last tick arrived **11.91 to 19.39 ns early**.

The [comparison files](../../.local/clock-evidence.zip) keep the original measurements in `.local/speed` and the new ones in `.local/clock`. They share the same input names. The reference chart for each is in its own folder.

## Repeat the experiment

To check this page without circuit tools, unpack the [original experiment](../../.local/speed-evidence.zip) and run `python clock_audit.py .local/speed spice/speed_runs.js` there. It checks all nine plotted voltages, the time-step comparisons, the receiver counts, the delay adjustment and both scans of pulse ordering. Run `python verify.py --raw` in either archive to check the included waveforms.

For transistor tests use ngspice 47, Magic, Netgen and the SKY130A models. The tested PDK revision is `c6d73a35f524070e85faff4a6a9eef49553ebc2b`. The programs use `$PDK_ROOT` or `~/.volare`. Keep the same model files when revisiting an output directory. The programs reuse completed traces.

```sh
python spice/speed.py --out .local/clock-run --suite clean charge
python spice/speed.py --out .local/clock-run
python spice/speed_report.py .local/clock-run
unzip -p .local/clock-evidence.zip .local/clock/speed_runs.js | diff -u - .local/clock-run/speed_runs.js
```

The first line runs the clean inputs and charge tests. The second adds noise, supply and temperature changes, and device variation. The last line compares the current drawing to its own reference. Use a new directory for a fresh simulation.

<details>
<summary>Count pulses from power-on and compare digital circuits</summary>

The [output latch](../../spice/speed.py) and [pulse circuits](../../spice/pulse_clock.py) need the [high-density cells](https://skywater-pdk.readthedocs.io/en/main/contents/libraries/foundry-provided.html) from the same PDK revision. Use `--hd` to point at a separate library. The two digital tests can take hours.

```sh
hd="${PDK_ROOT:-$HOME/.volare}/sky130A/libs.ref/sky130_fd_sc_hd"
python spice/speed.py --out .local/gated-run --suite clean noisy --gate "$hd"
export YOSYS=yowasp-yosys
uv run --no-project --with yowasp-yosys==0.71.0.0.post1285 python spice/pulse_clock.py --coarse --out .local/coarse-run --hd "$hd"
uv run --no-project --with yowasp-yosys==0.71.0.0.post1285 python spice/pulse_clock.py --out .local/pulse-run --hd "$hd"
```

The 200 MHz version uses `--coarse`. The 400 MHz version uses a finer counter. Both accept pulses directly. The earlier [arithmetic test](../../spice/tracker_power.py) received timestamps for free.

</details>
