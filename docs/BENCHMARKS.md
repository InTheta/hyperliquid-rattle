# Replay benchmarks

To measure the project on your own machine, run the [synthetic benchmark](../benchmarks/README.md).
The historical comparison below uses private BTC recordings and an external Rust
reference. You can regenerate its charts from the included measurements. Repeating
the exact workload requires access to those original inputs.

## Historical replay time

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
