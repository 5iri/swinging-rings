# Frozen ternary neuron in SKY130A

One master ring drives three binary inputs through complementary CMOS transmission-gate multiplexers. Each synapse retains both physical one-way gm banks. Its two static weight bits select +1, −1 or 0. A second ring sums the injection currents. A differential receiver observes its I tap, and a positive-edge DFF samples the result using the master’s buffered Q tap. The bench uses the transistor full-wave SHIL detector and current-steering bias and powers both rings, the buffers, input/configuration muxes, receivers and DFF from the same 1.8 V source.

The 27°C sweep uses one deterministic input vector per signed vote. The (+,−,+) weights implement signed marginal and unanimous votes by changing the three input polarities. The two-vote cases disable the third weight, leaving its devices connected. All six cases preserve the same circuit topology. At each output width scale, the first 450 ns measure the loaded master and output frequencies with the input banks and SHIL disabled. The reported detuning is 100 × (f_out / f_ref − 1) from this phase. Changing width also changes output transconductance and capacitance. This sweep measures circuit tolerance under that perturbation.

## Results

At TT, 22 of 24 deterministic trajectories met the clocked decision criterion. The two failures were the opposite signs of the smallest vote at −19.43% free detuning. In each case all six late DFF samples were wrong, and the analog output correlation had the opposite sign (−0.157 for +1 and +0.157 for −1). The larger vote margins tolerated this same width reduction. All six signed votes passed at each of the other three tested detunings.

| Output width scale | Measured free detuning | Qualified ±1 cases | Qualified ±2 cases | Qualified ±3 cases | Wrong late DFF samples |
|---|---:|---:|---:|---:|---:|
| 0.80 | −19.43% | 0/2 | 2/2 | 2/2 | 12/36 |
| 1.00 | −6.28% | 2/2 | 2/2 | 2/2 | 0/36 |
| 1.15 | +3.01 to +3.02% | 2/2 | 2/2 | 2/2 | 0/36 |
| 1.40 | +16.06% | 2/2 | 2/2 | 2/2 | 0/36 |

The accepted TT decisions first settled 45.4–94.7 ns after applying the vote. Four-sample confirmation took 191.5–240.8 ns and consumed **140.6–169.6 pJ** including startup. Fixed 2.053 µs attempts used 348.7–400.9 pJ across all cases. All successful TT cases first produced a persistent correct DFF sample before the scheduled SHIL enable. Subsequent samples therefore test retention through annealing; these data do not isolate an improvement due to SHIL.

At fixed width scale 1.15, both signs of margin one passed on each of two tt_mm seeds. Seed 1 realized −2.9% free detuning and produced 0/14 wrong late samples across both signs. Seed 2 realized +15.1% and produced 0/12. These are two sampled mismatch realizations. Temperature was 27°C throughout.

For the instrumented +1 TT trial at +3.01% detuning, the first persistent valid sample arrived 45.8 ns after apply. Startup through the fourth sample cost **152.14 pJ**. Of that, the master ring and buffers used 64.26 pJ, physical bias and SHIL used 28.14 pJ, and clock receiver plus DFF readout used 23.25 pJ. The remaining 36.48 pJ covers the output oscillator, input/configuration circuit and control sources. The initial 450 ns calibration cost 79.49 pJ, with 178.23 µW mean total power in the 150–450 ns frequency-measurement interval. The write/release interval used 36.22 pJ. The three time intervals and circuit-block shares describe overlapping dimensions of the same total.

## Timing, error and energy definitions

- The output starts from differential initial conditions. Its reset switches clamp it to the buffered master Q from 451–650 ns. Coupling reaches its enabled level at 653 ns and the physical SHIL path enables at 800 ns. The full observation lasts 2.053 µs.
- For each rising 0.9 V crossing on the physical clock, the scorer reads DFF Q 3 ns later. A positive vote requires Q ≥1.44 V and a negative vote Q ≤0.36 V. A trial qualifies when the last four or more clock samples are all correct and both master and output oscillate with at least 0.10 V² of late-window AC variance. Settling time is measured from 653 ns to the **first** sample of the final uninterrupted correct sequence. Confirmation time ends at the fourth sample. These times are retrospective and use the known expected decision.
- The CSV records wrong late samples and total samples within the final 300 ns. Repeated samples on one trajectory are correlated. The fraction of failed trajectories and the number of mismatch seeds are reported separately. The centered analog correlation is an additional diagnostic. The sampled-bit score evaluates DFF Q directly.
- The energy numerator integrates delivered energy from the 1.8 V rail plus the three ideal timing sources. It includes physical SHIL, bias, reference, mux, sensing and DFF currents and a 4 fF DFF load. Confirmed energy counts startup, the calibration window, writing and computation through the fourth confirmed sample. Full attempt energy runs through 2.053 µs on every trial including failures. Post-apply energy starts at 653 ns. Static configuration is strapped to existing rails. On-chip configuration memory, timing-source generation, routing extraction, training and external I/O are outside the circuit boundary.

## Reproduce

From the repository root with ngspice-47 and the official SKY130A model library installed under ~/.volare or PDK_ROOT, run the following commands. The runner retains the exact model selection, circuit snapshots, waveforms, logs, scores and a CSV. The runner exits 0 when all trials qualify, 1 when a completed sweep includes a scored failure and 2 on missing models or invalid simulation output.

~~~sh
python spice/frozen_neuron.py --out /tmp/neuron-tt
python spice/frozen_neuron.py --votes -1 1 --scales 1.15 --seeds 1 2 --out /tmp/neuron-mm
python spice/frozen_neuron.py --votes 1 --scales 1.15 --energy-breakdown --out /tmp/neuron-power
~~~

The [trial measurements](frozen_neuron_trials.csv) include one row for each uninstrumented circuit simulation. The runner's optional rail probes separately meter the reference ring and both buffers, the bias/SHIL cell, and the clock receiver plus readout cell. The probes draw zero terminal voltage.
