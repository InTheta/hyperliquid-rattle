# Replay benchmarks

To measure the project on your own machine, run the [synthetic benchmark](../benchmarks/README.md).
The historical comparison below uses private BTC recordings and an external Rust
reference. You can regenerate its charts from the included measurements. Repeating
the exact workload requires access to those original inputs.

## Checked builds on the same design

Each entry gives the first and repeat median in milliseconds. Each median
covers 12 trials. Both series used the same data, CPU and rotation protocol.
Shared host load varied. The smallest median in each column is bold.

| Build | Full · first | Full · repeat | Endpoints · first | Endpoints · repeat |
|---|---:|---:|---:|---:|
| Rust server reference | 2,620.50 | 2,317.68 | 106.69 | 66.61 |
| Rattle checked default | 666.17 | 640.29 | 27.90 | 17.34 |
| Rattle checked O3 | 380.32 | 404.60 | **21.93** | **13.97** |
| Rust same design | **211.75** | **217.56** | 24.87 | 15.61 |

The CSVs round each trial to 0.001 ms. A chart derived from the CSVs may
differ by 0.01 ms from the table calculated before rounding.
Percentages compare the difference in medians to the slower build's median.
A paired round compares the two elapsed times with the same round number
in a given series. The trials are descriptive, not a statistical guarantee.

**Rust won full snapshot generation. Checked Rattle O3 won the lighter replay.**
Both outcomes repeated on the same BTC recording. The comparison uses the
same revised queue design, so differences from the older Rust server adapter
do not determine the winner.

| Priority | Measured choice | Evidence |
|---|---|---|
| Emit every full L4 and L2 state | Rust, revised design | 44–46% less elapsed time than checked Rattle O3. Lower time in 23 of 24 paired rounds. |
| Apply all changes and emit only two states | Checked Rattle O3 | 10–12% less elapsed time than same-design Rust. Lower time in 22 of 24 paired rounds. |
| Minimize process memory on this sample | Both checked Rattle builds | 9 MiB median full-run peak RSS versus 10.125 MiB for same-design Rust. |
| Require a checked fill-size contract | Either checked Rattle build | Both use the same proof. O3 reduced elapsed time in both modes. |
| Predict live trading latency | No winner established | Neither batch benchmark measures tail latency, recovery or network overhead. |

[![Median time for the same queue design compiled in three ways](charts/same-design.svg)](charts/same-design.svg)

The two-snapshot test includes startup and seeding. The full-output test
adds repeated aggregation, serialization and writes. The ranking changes
when output volume changes. A proof of fill size gives no guarantee about
execution speed.

## Why run the checked O3 target?

Rattle's totality proof checks that the helper returns the smaller fill quantity.
It does not promise lower latency. Optimization, data layout, allocation and
output volume all affect execution time. The default checked build and the old
unproved O3 build differed in more than their proof settings. Comparing them
alone cannot isolate the cost of checking a proof.

We therefore built a **checked O3** target with compiler fallback disabled.
Its theorem hash matched the default target. Both checked builds passed the
same tests. The optimized target's executable matched its own verdict and
all four implementations emitted identical bytes in both historical workloads.
The 141,337-block validation applies to the default checked executable. The
optimized build was tested here on the smaller historical benchmark.

We repeated the same two-series protocol with the checked O3 target
in place of the unproved build. The chart isolates the three builds
of the revised design. The external Rust adapter remains in the CSVs for context.
Each series has a fresh timing baseline. Compare builds within one series.
The same-design rustc control has the same queue rules and checked arithmetic,
but its executable does not carry a Rattle verdict.

[First checked O3 series](data/checked-o3.csv) · [Repeat checked O3 series](data/checked-o3-repeat.csv) · [Build and run checked O3](BUILD.md#optimized-checked-build)

The optimized checked binary had SHA-256
`30b42c7314b6cf92b7b70efb2634986dbd286ccd088326d0737bc2915c411ec4`.
The two checked builds shared theorem SHA-256
`1dec7e968aef36abfda009380782e7522b71dd95f02ae15d3acef1c47fb9479d`.

## Earlier comparison with an unproved O3 build

![Two sets of twelve trials for four builds, with all snapshots and with just the endpoints](charts/replay.svg)

The checked Rattle executable finished the full replay in **913 ms and 571 ms**
across two series. The original Rust test adapter took **3,439 ms and 2,055 ms**.
Rust compiling the same revised data structure took **242 ms and 186 ms**.
The results support the revised design. They do not establish a general speed
advantage for either language.

## Peak memory

![Median peak RSS for all four builds, in MiB](charts/memory.svg)

The checked executable used **9 MiB** in both full-output series. The original
reference used about **33 MiB**. These measurements include each process's
runtime, buffers and test harness.

## What was timed

The input was a 64,112-order BTC seed followed by 12,234 changes in 313 blocks
over approximately 24 seconds. The longer [historical validation](../VERIFICATION.md)
was a separate correctness exercise.

- **Full replay** emitted 314 complete L4 and exact-price L2 snapshots, including
  the seed. The stream was 890,548,128 bytes.
- **Endpoints** retained all mutations and emitted only the opening and closing
  states. The closing marker was renumbered to keep the two checkpoints consecutive.
  This still includes initialization, input decoding, two snapshots and process startup.

Both runs used Linux x86-64 on a shared Xeon Gold 6136 with CPU affinity to logical
processor 17. The runner checked output hashes for equality before timing. Each
series rotated execution order across 12 trials per build and sent timed output
to `/dev/null`. Each CSV row is one wall-clock duration with child CPU time and
peak resident set size. Host contention varied. Treat the medians as observations
of these whole processes. These measurements cannot predict live latency or
attribute timing differences to proof checking.

| CSV variant | Build |
|---|---|
| `reference` | External Rust server order book, Cargo release test adapter using minimal orders |
| `verdict` | Rattle executable emitted by the checked Bazel target, including the fill-size contract |
| `rattle` | Rattle compiler with `-O3 --unproved` |
| `control` | Same algorithm compiled with rustc 1.91.0, `-O -C overflow-checks=yes`, after removing dialect and contract lines |

Rattle revision `3237c1496bb7566637d2bacf51c67d8c984d4e56`.
The checked executable used in these trials had SHA-256
`784c6b57fe777d79cbc6316010c8ff4500b146396d4b64e5fe00f80f1f4cec09`.

## Regenerate the charts

From the repository root, run the following with Python 3.12. No plotting
dependencies are required.

```sh
python3 docs/charts/render.py
git diff -- docs/charts
```

The renderer requires one row per build, round and workload in each of the
[first](data/verdict.csv) and [repeat](data/verdict-repeat.csv) CSVs. The two
time panels have independent zero-based scales. The memory panels use the same
scale. To contribute new measurements, include the command, machine, build
identities, workload, trial ordering and correctness check described in the
[contribution guide](../CONTRIBUTING.md).
