# Replay benchmarks

To measure the project on your own machine, run the [synthetic benchmark](../benchmarks/README.md).
The historical comparison below uses private BTC recordings and an external Rust
reference. You can regenerate its charts from the included measurements. Repeating
the exact workload requires access to those original inputs.

## Is Rattle faster than Rust?

[![Rattle used 19% less time with two snapshots. Rust used 17% less time with 314.](charts/btc-replay.png)](data/snapshot-followup.csv)

We replayed the same 12,234 BTC changes and varied how often we serialized the book. Each percentage uses the slower median as its denominator. The win counts compare the two builds within each numbered round of the [follow-up](data/snapshot-followup.csv).

| Output | Checked Rattle O3 | Same-design Rust | Lower time |
|---|---:|---:|---|
| 2 snapshots, 5,674,176 bytes | 13.44 ms | 16.59 ms | Rattle in 52/60 rounds |
| 314 snapshots, 890,548,128 bytes | 125.44 ms | 104.01 ms | Rust in 15/15 rounds |

The same median winner appeared in all three series per mode. Individual runs varied. Rust won only 5 of 12 full-output rounds in series A despite having the lower median. Treat the percentages as descriptions of this follow-up on a shared machine. We did not measure an intermediate checkpoint interval, network latency, durable disk writes or the matching loop in isolation.

## Build and size measurements

[![Rust rebuilt faster. Rattle produced a smaller executable.](charts/build-costs.png)](data/builds.csv)

| Metric | Rattle | Rust |
|---|---:|---:|
| Rebuild, median | 11.4828 s | 0.3173 s |
| Original executable | 209,720 B | 3,934,384 B |
| After GNU strip --strip-all | 187,368 B | 388,504 B |
| Full-output median peak RSS, series A and B | 9.375 MiB | 10.875 MiB |

We timed the two developer workflows on the same shared x86-64 Linux host with compilers installed, caches populated, one warm-up each and three timed rounds alternating build order. For each round we changed a trailing comment in the same source to trigger work. These are warm edit-to-binary times. A logic change can invalidate more cached proof work. The one-time [Rattle bootstrap](BUILD.md) is excluded.

- **Rattle** ran `HL_O3=1 ./verify-rattle.sh` with an isolated Bazel package name and matching proof imports. This includes batch Bazel startup, cached dependencies, checking the theorem artifact and comparing the verdict to the executable. Some actions were cache hits.
- **Rust** ran `compile_control` from [the benchmark harness](../benchmarks/run.py), including removing annotations, writing the source and invoking rustc 1.91.0 with optimization and overflow checks. There was no Cargo dependency build or corresponding proof step.

Sizes refer to the original timing binaries. The Rust executable contained debug information and used dynamic linking. Rattle used static PIE. We stripped copies of both and checked their two-snapshot output byte for byte. Sizes exclude shared libraries, proof files and compiler installations. The [CSV](data/builds.csv) repeats these fixed byte counts alongside the three rebuild times. The separate memory figures come from [series A](data/snapshot-a.csv) and [series B](data/snapshot-b.csv).

## What improved within Rattle?

**Reusing one output buffer cut checked Rattle’s full snapshot time by 59–63%.**
The matching rules and wire format stayed the same. Each pass through a price
level now writes its orders and adds their sizes together. Only the populated
part of the buffer goes to stdout.

[![Median full snapshot times in three paired comparisons](charts/snapshot.svg)](#snapshot-serialization-experiment)

| If you care most about… | What the measurements support |
|---|---|
| Full snapshots after every block | Rust compiling the new algorithm had the lowest median in all three series. In the follow-up it took 104 ms versus 125 ms for checked Rattle O3. |
| Processing changes with little output | Checked Rattle O3 had a lower median than same-design Rust in all three series. The effect of buffer reuse alone varied across runs. |
| Memory | Reuse raised Rattle’s median peak RSS from 9 to 9.375 MiB. Same-design Rust used 10.875 MiB in these runs. |
| A checked fill rule | The Rattle build verifies that the fill size equals the smaller available quantity. This contract makes no timing guarantee. |

These are batch replays on a shared host. For live trading latency or capacity,
the results are inconclusive. See [methods, timings and raw data](#snapshot-serialization-experiment).

## Snapshot serialization experiment

All Rattle builds in this section used checked O3 with fallback disabled.
The baseline is commit `b36e4f1`. The prior code allocated separate vectors
for orders and levels and appended four byte slices per row. The new code
reserves a reusable array of 32-byte rows, scans each side once and writes
one contiguous span. The same source, minus the Rattle annotations, was
also compiled with rustc 1.91.0 with optimization and checked overflow.

[Series A](data/snapshot-a.csv) and [series B](data/snapshot-b.csv) each
rotated four processes over 12 rounds on logical CPU 21. Each program
reproduced the existing Rust reference output digest before timing.
The machine was shared. In particular, the endpoint runs had scheduling
outliers up to 790 ms. We kept every observation. Full-output median CPU
time fell by 62–64% in the two series. Peak memory includes the process and
the buffer's retained high-water capacity.

The [follow-up](data/snapshot-followup.csv) used the same candidate binaries
on logical CPU 17. We timed direct process launches without the external time
and timeout wrappers. One warm-up preceded 60 endpoint and 15 full rounds,
rotating the two checked Rattle builds and current Rust control. Peak RSS
was not collected for this series. Compare within a column, since the host
load and timing wrapper changed.

| Median wall time in ms | A | B | Follow-up |
|---|---:|---:|---:|
| Full · Rattle before | 468.36 | 380.19 | 336.27 |
| Full · Rattle now | 177.39 | 154.42 | 125.44 |
| Full · Rust now | **169.67** | **123.77** | **104.01** |
| Endpoints · Rattle before | **20.16** | 31.79 | 14.91 |
| Endpoints · Rattle now | 34.48 | **21.69** | **13.44** |
| Endpoints · Rust now | 41.77 | 28.16 | 16.59 |

Full output covers 314 snapshots and 890,548,128 bytes. Endpoints retains
all 12,234 changes and emits only the two boundary states. Startup, seeding
and serialization are included in both modes. All timed executions wrote to
the null device. The endpoint result cannot isolate the cost of matching.
The new checked O3 binary had SHA-256
`81f694165f7d49a9933639c11a28e46bac888c6dea9169f3d8ae96b08fedbaa9`.

## Earlier experiments at b36e4f1

The remaining charts use the previous serializer. They preserve the original
comparison with the external Rust server and are not current performance figures.

### Checked builds on the same design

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

For the two comparison PNGs, run `python3 docs/charts/compare.py` with Pillow (tested with 10.2.0) and the Debian DejaVu Sans fonts installed. For the SVGs, run the following with Python 3.12 from the repository root. No plotting dependencies are required for those charts.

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
