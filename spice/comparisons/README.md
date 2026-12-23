# Can C change what A and B remember?

**Yes. Start A at 0 ns and B at 6 ns. Moving C from 3 to 9 ns flipped the bit stored between A and B.** Cutting one link removed that effect. A direct digital vote got the order right at much lower energy.

[Why we retired the digit timer](#why-retire-the-single-ring-timer) · [Voltage tests](#which-input-is-higher) · [Reproduce the results](#reproduce)

## One loop, two orders

We [programmed three rings](../triangle.py) to repel their neighbors. Each pair tries to tick half a turn apart. If A and B succeed and B and C succeed, A and C are together. The [ideal model](https://arxiv.org/pdf/1009.6004) predicts two compromises, A–B–C or A–C–B, each spaced a third of a turn apart.

Each ring gets 720 mV. We write `10` into each [link](../rev1_edge.spice) and stop the programming clock. Then we release the rings a few nanoseconds apart and enable the links. Each time B rises it stores whether A is high. C samples B and A samples C the same way.

| Both tests start A at 0 ns and B at 6 ns | C at 3 ns | C at 9 ns |
|---|---:|---:|
| Loop, B's position after A | 239.8° | 120.0° |
| Loop, bits A–B / B–C / C–A | 000 | 111 |
| C–A cut | 010 | 010 |
| All links off | 100 | 110 |

Times are relative to A. We ran [two separate power-ups](move_c.csv) per circuit. Only the C release voltage changed. All 44 recorded columns of the two loop runs were identical through the first 265 samples, up to C’s earliest release. A turn took about 47.1 ns with ticks 15.7 ns apart.

**What did the links buy?** We played all six permutations of 0, 3 and 6 ns on one powered circuit, then the 0, 6 and 9 ns case. At typical process, 27 °C, 1.8 V, the spacing in the loop stayed within 1.1° of a third of a turn.

| Circuit | A–B bit right | Majority right | Even spacing in the right order |
|---|---:|---:|---:|
| Closed loop | 7/7 | 7/7 | 7/7 |
| C–A cut | 3/7 | 3/7 | 0/7 |
| All off | 5/7 | 7/7 | 0/7 |
| Direct arrival vote | 5/7 | 7/7 | — |

With all links off, a software vote on the three stored bits still got every answer. The loop made the answer available at each link. The direct circuit uses three flip-flops to store which input arrived first in each pair and gates to take the vote. It has no need to generate a rhythm.

We put 12 fF of total output load on each design. The direct vote used **0.229 pJ** per trial against **280 pJ** for the loop at a maximum step of 0.175 ns. At 0.35 ns the means were 0.224 pJ and 281 pJ. Both got 7/7 at both steps. Both costs cover the full 1.2 µs trial.

Does the long wait explain the difference? Between the first start and enabling the links, just 30 ns, the three rings and readers already spent **6.84 pJ** against 0.151 pJ for the digital circuit. This interval excludes the first 60 ns of setup and all time with coupling enabled. The comparison is specific to these circuits and this schedule.

**All three mismatch runs failed the seven-start test.** With mismatch disabled, the loop and direct vote both got 7/7 at each of the three settings. Enabling transistor mismatch gave the following [results](triangle.csv) with one draw per setting.

| Model, seed 1 | Loop, all three bits right | Direct vote right | Loop error in start order |
|---|---:|---:|---|
| tt_mm | 6/7 | 7/7 | B, A, C gave `111` instead of `000` |
| ss_mm | 6/7 | 7/7 | B, C, A gave `000` instead of `111` |
| ff_mm | 6/7 | 7/7 | B, A, C gave `111` instead of `000` |

In each miss the rings settled into a steady rhythm in the wrong order. Agreement among all three readers did not guarantee a correct answer.

## Which input is higher?

Hold A at 732 mV and B at 708 mV. Connect the rings both ways. Each tries to pull the other into step. Watch when their outputs rise, in nanoseconds after the input changes.

| Turn | A rises | B rises | A leads by |
|---|---:|---:|---:|
| First shown | 322.40 | 325.82 | 3.42 |
| Next | 368.51 | 372.01 | 3.50 |
| Next | 414.72 | 418.13 | 3.41 |

When B rises, the circuit stores whether A is high. The six late reads were `111111`. Switch both connections off. A now takes 36.8 ns per turn and B takes 47.8 ns. A laps B and the same reader gives `110110`.

We wrote `01` into [two storage bits](../rev1_edge.spice), played the inputs, then wrote `10` without powering down. The first setting favors rising together, the second half a turn apart. That reverses the intended comparison. The 740 mV coupling bias stays fixed. We can write a setting. We have no on-chip learning rule.

| Connection | Final bit correct | Also in step and correct on every late read |
|---|---:|---:|
| Both ways | 74/84 | 54/84 |
| A drives B | 57/84 | 28/84 |
| B drives A | 57/84 | 28/84 |
| Both off | 28/84 | 0/84 |
| Direct voltage comparator | 84/84 | — |

These are 14 signed differences at each of three midpoints (680, 720 and 760 mV), each played under both settings at typical process, 27 °C, 1.8 V. Cutting a direction removes its drive while leaving its transistors attached. The [direct comparison](../strongarm.spice) uses a [StrongARM latch](https://seas.ucla.edu/brweb/papers/Journals/BR_Magzine4.pdf) with a writable output polarity.

On a separate eight-decision run at ±8 and ±24 mV, both got 8/8. The pair used **84.48 pJ** per decision and the direct comparator **0.160 pJ** at the finest steps tested. Reversing both startup and input order gave the same eight correct decisions. [Voltage sweep](order.csv) · [Timing and energy checks](resolution.csv)

## Can we tell whether two voltages are close?

For small differences the rings can take turns, `ABAB`. At larger differences one can lap the other, `ABAAB`. We chose “close” to mean within 32 mV **after** inspecting the sweep. It had no points between 32 and 48 mV.

Sorting the [rising edges](https://arxiv.org/pdf/1607.01983) in software classified 84/84 exploratory plays with both connections, 67/84 with either one-way link and 42/84 with both off. Always answering “close” gets 60/84.

The first physical reader forgot the previous pair and accepted `ABBA` and silence. The [revised reader](../turns.spice) requires each ring to occupy either odd or even positions, never both. It passed [15/15 separated pulse tests](logic.csv), up from 7/15. Closely spaced rises can still fool it.

We then played −7, +41, 0, +21 and −55 mV around 720 mV twice, once per coupling sign. The direct circuit used two comparators with opposite offsets. Input widths of 4 and 8.5 µm put the nominal trip between 34 and 36 mV in a separate sweep. At nominal settings both designs got 10/10. Either one-way link alone also got 10/10, both off 7/10.

Across [45 operating conditions](match.csv), the coupled pair got all ten decisions right at 23/45 settings. The dual StrongARM comparator did so at 42/45. Requiring two detected rises on each ring reduced the pair to 20/45.

**Mean energy per decision was 93.5 pJ for the coupled pair and 0.58 pJ for the dual StrongARM**, about 161 times as much for the rings. Each mean includes all 450 decisions for that circuit, including errors. The three nominal wiring controls are separate.

- At slow process, 85 °C, 1.71 V, the rings alternated at −7 mV. The reader switched to “far” after two rises 0.69 ns apart. [Halving the time step](match_resolution.csv) preserved that miss.
- At the mixed sf corner and −40 °C, across three supplies the rings produced 321 rises and their receivers produced zero. Constant “far” got 12/30 right by coincidence.
- All six direct-comparator errors were at +41 mV and 85 °C. The offset also moves with operating conditions.

## Why retire the single-ring timer?

An MNIST-1D digit has 40 heights. Software rounds each height times 16 to a signed byte, takes 39 differences and sends up or down pulses for changes of at least 16 counts. Every pulse restarts the timer. If the next pulse is opposite, the gap can set one of two bits. Up then down signals zero. Down then up signals six.

**A 2, a 5 and a 9 produced exactly the same input.** Test examples [88, 124 and 715](../test_comparisons.py) all sent one down pulse on change 22 and one up pulse on change 24. Even a perfect circuit with those two pins and the same reset must answer these three examples alike.

### What did the extra turns add?

| Rule on 1,000 test digits | Zero precision | Six precision | Zero balanced accuracy | Six balanced accuracy |
|---|---:|---:|---:|---:|
| Wait at least 4 samples | 100/229 | 95/191 | 91.84% | 92.65% |
| Accept 4–8 only | 99/159 | 94/152 | 95.19% | 94.26% |
| Repeat every 10 samples | 100/185 | 94/169 | 94.29% | 93.31% |

Precision asks how many calls were right. Balanced accuracy averages the hit rate on that digit and the rejection rate on all others. Repeating the window added **42 false calls for one true call** across zero and six. Across all ten labels, repetition lowered balanced accuracy on seven, tied on two and helped only digit 2. This isolates repetition in software. The stopped circuit acts as a one-shot delay and also has slightly different transistor sizes.

Zero and six were the favorable cases. We picked the best of 54 periodic rules for each label on 3,200 training digits. On the test set the [other eight](digits.csv) had 8.33–28.53% precision. The ten detectors chose several labels on 716 digits, none on 198, and just one on 86.

### Where did the information go?

Give a decoder the **test answers** and let it choose the most common label for each distinct pattern. This gives an upper bound on these 1,000 examples for any fixed rule that sees only that pattern.

| What reaches the decoder | Distinct patterns | Maximum correct |
|---|---:|---:|
| [All 39 signed pulse slots](../test_comparisons.py) | 870 | 948 |
| [Which gaps occurred in each direction](../gap_audit.py) | 196 | 657 |
| [Ten periodic detector bits](all_patterns.csv) | 60 | 547 |
| [Only the zero and six bits](patterns.csv) | 4 | 280 |

For example, 669 inputs produced `00`. The most frequent label in that group was four, with just 92 examples. Choosing the most common **training** label for each pattern gave 501/1,000 with all ten bits and 274/1,000 with two. Unseen patterns got the most common training digit.

### Does the 4–8 window survive?

No. At 27 °C and 1.8 V the repeating ring accepted 4–8 at typical process, 5–10 at slow process and 4–7 at fast process, within gaps 1–10. At fast process, −40 °C and 1.89 V it accepted **3–6 and 10**. A pulse restarts the ring, then it runs at its own rate. Nothing makes it track the input clock. These tests assume 2 ns per sample, or 500 million samples per second.

| Circuit | Process, voltage and temperature | Nominal mismatch | Mismatch at extremes |
|---|---:|---:|---:|
| Repeating ring | 12/45 | 32/32 | 0/16 |
| One shot | 14/45 | 32/32 | 0/16 |
| Gated counter | 45/45 | 32/32 | 16/16 |

Each pass requires all ten gaps in both directions and the other output low throughout the 2 ns read. The repeating ring passed 1/9 slow and 3/9 fast conditions. Both extreme settings failed even before we added mismatch. Those 16 failures alone tell us nothing about how much mismatch matters.

Halving the maximum time step from 90 to 45 picoseconds preserved all 120 ring and counter decisions at typical, slow and fast process, 27 °C, 1.8 V. [Every window](gaps.csv)

The [counter](../gap_cells.spice) uses three bits to count 0–4. Entering 4 flips a fourth bit that holds the window. An exact repeating window has ten distinct starting positions, so four binary storage bits are the minimum. This bound does not apply to a plain wait. We gated the ideal clock source ahead of every receiver and removed the input inverter. It sent 2,637 of 3,900 possible ticks, none before the first event. Three empty frames had zero ticks and averaged 0.032 pJ including reset and leakage.

On [100 nominal traces](pulse_energy.csv), ten per digit, each circuit matched all 200 expected bits. The ring used **1.73 pJ** per digit and the counter **3.82 pJ**. That energy advantage starts at precomputed pulse pins. Both omit sampling, conversion, subtraction and pulse generation. The counter also omits creating the gated clock. The timer geometry is fixed. The rule search, dead-time control and ten-label results are software.

## How we checked

These are schematic SKY130A simulations. The [45 process, voltage and temperature settings](../pvt.py) cross tt, ss, ff, sf and fs with −40, 27 and 85 °C and 1.71, 1.80 and 1.89 V. Nominal means tt at 27 °C and 1.80 V. The two extremes below are ss at 85 °C and 1.71 V and ff at −40 °C and 1.89 V.

| Saved data | Rows | Operating conditions and mismatch actually included |
|---|---:|---|
| [gaps.csv](gaps.csv) | 285 | **93/93** for each of three circuits. All 45 settings plus 32 nominal tt_mm seeds (1–32) and eight seeds (1–8) at each extreme, ss_mm and ff_mm. Six extra half-step checks cover the ring and counter at tt, ss and ff at 27 °C and 1.80 V. |
| [pulse_energy.csv](pulse_energy.csv) | 200 | Nominal only, 100 inputs per circuit at a 0.09 ns step. |
| [match.csv](match.csv) | 930 | All 45 settings for the pair and dual StrongARM, **zero mismatch**. Three wiring controls at nominal only. |
| [match_resolution.csv](match_resolution.csv) | 80 | Nominal and both extremes at 0.175 ns, nominal at 0.0875 ns. No mismatch. |
| [order.csv](order.csv) | 420 | Nominal tt only. Three input midpoints, no mismatch. |
| [resolution.csv](resolution.csv) | 192 | Nominal tt only. Input order and step checks, no mismatch. |
| [triangle.csv](triangle.csv) | 112 | Loop and direct vote at nominal and both extremes, then **one mismatch draw per setting** (seed 1 in tt_mm, ss_mm and ff_mm). Cut and disconnected controls only at nominal. Half-step checks only for the nominal loop and direct vote. |
| [move_c.csv](move_c.csv) | 8 | Nominal only, two independent starts per wiring. |
| [logic.csv](logic.csv) | 15 | Nominal only, separated pulse sequences on the original and revised readers. |
| [digits.csv](digits.csv), [patterns.csv](patterns.csv), [all_patterns.csv](all_patterns.csv) | 30, 4, 60 | Software on MNIST-1D. No circuit simulation. |

Repeated starts and finer time steps do not add independent mismatch samples. These counts cannot estimate factory yield.

- **One bit** must stay below 10% or above 90% of the supply throughout the read. An uncertain bit fails.
- **Two rings** have 600 ns per input. We check the final 10 ns of the physical output. The stricter order check requires matching reads 3 ns after each late B rise with time to read, at least three B rises bracketed by A, mean periods within 1%, phase drift at most 10°, and both differential swings at least 0.6 V. The proximity circuit observes the final 300 ns on a fixed external schedule.
- **Three rings** have 1,200 ns per start. In the final 600 ns each complete turn must contain one rise of each neighbor. We require at least four complete turns per ring, periods within 1%, all three swings at least 0.6 V, every gap within 15° of the target and drift at most 10° per link. We score the physical bits separately over the same 600 ns.
- **Energy** sums net power at every simulated source over time, including startup, writes and resets. The first trial pays for initialization. External creation of voltages, clock signals and resets, layout wiring, noise and silicon remain untested.

### Reproduce

Use Python 3.12 with NumPy 2.3.5 from the project root. Run `python spice/test_comparisons.py` for the fast checks without a circuit simulator.

Each command prints one CSV with a single header. The first three use the [original MNIST-1D data](../../sim/mnist1d/README.md). The remaining commands require ngspice 47 and SKY130A revision `c6d73a35f524070e85faff4a6a9eef49553ebc2b`. Set `PDK_ROOT` to the directory containing `sky130A` or use `~/.volare`. Full circuit runs can take hours.

```sh
python spice/gap_audit.py digits         > digits.csv
python spice/gap_audit.py patterns       > patterns.csv
python spice/gap_audit.py all_patterns   > all_patterns.csv
python spice/gap_audit.py gaps           > gaps.csv
python spice/gap_audit.py energy         > pulse_energy.csv
python spice/pair_order.py range         > order.csv
python spice/pair_order.py fine          > resolution.csv
python spice/pair_order.py match         > match.csv
python spice/pair_order.py match_fine    > match_resolution.csv
python spice/triangle.py causal          > move_c.csv
python spice/triangle.py stress          > triangle.csv
```

The gap and triangle commands already include the finer steps listed above. `logic.csv` records a separate historical reader check and has no suite in these runners.
