# Run the synthetic benchmark

This benchmark compares two builds of the same queue algorithm. It generates
all inputs locally, so no network, exchange account or private historical data
is required after setup. The [historical replay charts](../docs/BENCHMARKS.md)
describe a different workload and include a separate Rust reference implementation.

## Run from the repository root

Complete the [build](../docs/BUILD.md) first. Keep `RATTLE_ROOT` set in your
shell. The runner also requires Python 3.12, a Rust compiler with edition 2021
support and about 100 MiB of temporary space. The tested compiler was rustc 1.91.0.

```sh
./demo.sh
python3 benchmarks/run.py
```

To select an existing trusted binary or change the trial count and seed, use

```sh
python3 benchmarks/run.py \
    --book "$RATTLE_ROOT/rattle/bazel-bin/hl_replay/hl_replay" \
    --runs 20 --seed 42
```

The binary lookup order is `--book`, then `BOOK`, then the build under
`RATTLE_ROOT`. The runner trusts the selected executable. Use the current
checkout's checked build. Running code from an unknown source is unsafe.

## Workload and measurement

* The default seed is 42. Each side starts with 1,024 price levels and four
  orders per level. Most edits occur near the spread. Cancellations, priority
  insertions, quantity changes and exact maker fills keep the depth stable
  after each pair of changes. There are 16,384 changes in total.
* **Full** emits the seed and a full L4 and L2 snapshot after each of 128 blocks.
* **Endpoints** applies identical changes, with intermediate checkpoints omitted
  and the closing height renumbered to 2. Only the opening and closing snapshots
  are emitted. This still includes process startup, decoding and initialization.
* The runner builds a temporary Rust control from `book.rt`. It strips the three
  Rattle annotation lines and compiles with `rustc --edition 2021 -O -C overflow-checks=yes`.
  A change to the expected annotations stops the comparison.
* Before timing each mode, both binaries must emit the expected byte count and
  match byte for byte. The runner prints SHA-256 digests for the binaries, the
  inputs and the matched outputs. This warm-up also populates file caches.
* Timed runs alternate which binary starts first. Each gets ten fresh processes
  per mode by default. Compilation, data generation and output comparison are
  excluded. Timing covers launching the child process through its exit, with
  output serialized to the null device. The summary reports median, minimum
  and maximum wall-clock milliseconds. Lower is faster.

With the default seed, full output is 42,278,976 bytes and endpoints output
is 655,488 bytes. For a useful comparison, record the CPU, OS, toolchain
versions, seed, digests and load. Repeat on an idle machine. These are batch
replay times. They cannot establish individual update latency, live feed
capacity or the cost of proving a program. Because both builds share the
algorithm, use `./demo.sh` for independent correctness checks.

## Compare checked optimization levels

```sh
HL_O3=1 ./demo.sh
python3 benchmarks/run.py --book "$RATTLE_ROOT/rattle/bazel-bin/hl_replay/hl_replay.o3"
```

The runner names the lower median for each mode. It divides the time saved
by the slower median to report a percentage. The small-gap reminder below
5% is a prompt to repeat, not a significance test. A proof can establish
properties of an implementation without making that implementation faster.
