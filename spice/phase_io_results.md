# Clocked SKY130A readout and input configuration

The schematic uses a differential receiver and a rising-edge master/slave DFF. A second DFF stores one configuration bit and drives transmission-gate input multiplexers. The data receiver uses two minimum-width PMOS source followers to isolate the ring from the switching drains of the sense amplifier. Both receiver and DFF take power from the 1.8 V supply.

## Measurements

| °C | Bare MHz | I pull | I + Q pull | Clocked errors / edges | Setup D fall / rise | Hold D fall / rise |
|---:|---:|---:|---:|---:|---:|---:|
| -40 | 13.930 | -0.242% | -0.480% | 0/9 | 80 / 120 ps | -20 / -80 ps |
| 27 | 25.548 | -0.240% | -0.480% | 0/17 | 80 / 120 ps | -20 / -60 ps |
| 85 | 35.270 | -0.239% | -0.481% | 0/23 | 80 / 100 ps | -20 / -60 ps |

The negative pulling values are the frequency changes from the unloaded ring. All three copies in each trial have identical ring geometry, supply, initial conditions and nominal TT device parameters. The first copy provides the bare control. The second drives a differential I receiver with a clocked DFF. The third also drives a receiver on its Q taps to clock the DFF. A configuration write switches this third ring’s digital output from the normal phase to its complement. The count includes rising clock edges from 300 ns onward and excludes the interval surrounding reconfiguration. The 0.5% criterion applies to absolute fractional frequency change for either loading case.

In an initial 27°C comparison, direct connection of both receiver input pairs to I and Q shifted the ring by −1.00%. The control omitted Xfp, Xfn, Xlp and Xln and connected the gates of Xpos and Xneg directly to p and n. The source followers reduced the shift to −0.480%. This leaves only 0.020 percentage points of schematic margin for the two-receiver case. Additional fan-out, extracted parasitics and device mismatch require separate measurements.

The analog input test writes both values into a configuration DFF. Two muxes select the normal or exchanged differential rails. Each mux switches between 0.55 V and 1.70 V into 20 fF. The summary records the largest output error across five settled samples with both polarities; the bench threshold is 10 mV. The stimulus is a voltage source, so this test does not characterize mux loading on an upstream ring.

## Timing interpretation

The DFF drives 5 fF. Its data and clock sources use 200 ps linear full-swing transitions. Setup is positive for D arriving before the rising clock’s 50% crossing. Hold is positive for D leaving after the crossing. Falling and rising labels refer to the **D transition** for both tests. For hold, Q is expected to capture the previous D value. A negative hold boundary is possible because the internal master latch can close before the external clock midpoint.

Each trial preloads Q to the opposite value. A passing trial must toggle to the requested rail, produce one 50% transition in the observation window and keep clock-to-Q delay within 10% of its unconstrained value. The reported boundary is the first sampled passing offset for which all larger offsets pass. The sweep uses 20 ps spacing near the aperture and a ±2 ns control at the ends. These bounds are specific to the stated slews and load. They do not establish metastability MTBF or extracted cell timing.

## Reproduce

```sh
python spice/phase_io_bench.py --out /tmp/phase-io --temp -40 27 85
```

The runner uses ngspice and the SKY130A `tt` section, writes generated decks, waveforms, logs and timing results in a unique directory, and exits nonzero if pulling, mux settling or sampled logic fails. These runs used ngspice-47 and SKY130A c6d73a35f524070e85faff4a6a9eef49553ebc2b. [Cell netlists](phase_io.spice) · [Bench](phase_io_bench.py) · [Temperature summary](phase_io_summary.csv) · [DFF timing sweep](phase_io_timing.csv)
