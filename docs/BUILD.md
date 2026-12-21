# Build and test

Run the commands in Bash on **x86-64 Linux with AVX2**. This guide uses a dedicated sibling checkout of Anthropic’s compiler. Keep the two directories separate. The build writes a generated package into the compiler checkout.

## Prerequisites

| Component | Tested setup or requirement |
|---|---|
| Hardware | AVX2, at least 32 GiB RAM for bootstrap, ample disk space for compiler artifacts, Bazel caches and recordings |
| Host tools | Bash 4.4+, GNU coreutils 8.31+, Git, GCC, rustup and network access for dependencies |
| Python | Python 3.12 with venv and pip |
| Bazel | Bazel 9.3.1 or [Bazelisk](https://bazel.build/install/bazelisk) installed as `bazel` so the compiler’s `.bazelversion` selects the version |
| Optional comparison build | Rust with edition 2021 support for the [synthetic benchmark](../benchmarks/README.md) |

Check the current environment before starting.

```bash
uname -m
grep -m1 -ow avx2 /proc/cpuinfo
python3 --version
rustup --version
command -v gcc git bazel
df -h .
```

## 1. Set up the project

If you already have the project, start in its root and skip the clone and `cd` commands.

```bash
git clone https://github.com/InTheta/hyperliquid-rattle.git
cd hyperliquid-rattle
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
```

## 2. Bootstrap the compiler once

If you already have the pinned compiler built, set `RATTLE_ROOT` to the **absolute root of that Git checkout**, containing both `antt/` and `rattle/`, then skip to step 3.

```bash
git clone https://github.com/anthropics/rattle.git ../rattle
export RATTLE_ROOT="$(realpath ../rattle)"
git -C "$RATTLE_ROOT" checkout --detach 3237c1496bb7566637d2bacf51c67d8c984d4e56
(cd "$RATTLE_ROOT/antt" && rustup target add x86_64-unknown-linux-musl)
(cd "$RATTLE_ROOT/rattle" && ./bootstrap.sh)
test -x "$RATTLE_ROOT/rattle/build/rattle"
```

Run the rustup command in `antt/` so its toolchain file selects the required nightly. The [pinned upstream guide](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/README.md#building-from-source) estimates four to six hours on 12 cores. Some stages can be silent for an hour. Bootstrap checks that the last two compiler stages match.

## 3. Build the checked replay executable

From the project root, run the complete suite.

```bash
./demo.sh
export BOOK="$RATTLE_ROOT/rattle/bazel-bin/hl_replay/hl_replay"
test -x "$BOOK"
```

The script calls [verify-rattle.sh](../verify-rattle.sh), which copies [book.rt](../book.rt), [the specification](../specs/Lib.antt) and [the proof](../proofs/Lib.antt) to `$RATTLE_ROOT/rattle/hl_replay`. Edit the project sources here. Generated copies are refreshed on each build.

Bazel builds `//hl_replay:hl_replay`. The script requires a nonempty theorem file and compares the published executable byte for byte with its verdict. It prints both executable and theorem hashes. For a build without the Python tests, use `./verify-rattle.sh`.

### Success checks

| Test | Expected result |
|---|---|
| `cases.py` | 5 positive and 13 rejection cases |
| `model.py` | 10 seeds and 1,000 matching states |
| `invariants.py` | 14 proved obligations for the mathematical model |
| `test_views.py` and `test_historical.py` | 14 tests pass, ending in `OK`. |

The test suite deliberately triggers panics in child processes. A successful run exits with status zero. For the limits of the guarantees, read [VERIFICATION.md](../VERIFICATION.md).

## Subsequent sessions

```bash
source .venv/bin/activate
export RATTLE_ROOT="$(realpath ../rattle)"
export BOOK="$RATTLE_ROOT/rattle/bazel-bin/hl_replay/hl_replay"
./demo.sh
```

You can now [run the demo](../README.md#2-generate-the-three-states-and-start-the-server) or [benchmark it](../benchmarks/README.md).

## Troubleshooting

| Symptom | Check |
|---|---|
| Script exits before Bazel starts | Run `git -C "$RATTLE_ROOT" rev-parse HEAD` and compare with the pin. Check that `$RATTLE_ROOT/rattle/build/rattle` is executable. |
| `Refusing to overwrite hl_replay` | Use a dedicated compiler checkout. The build requires its own generated marker in an existing directory. Preserve any unrelated work there. |
| Wrong compiler or target | Check `rustup show active-toolchain` inside the compiler’s `antt/` folder and repeat the target installation there. |
| Bazel runs out of space | Set `HL_BAZEL_ROOT` to an absolute, private cache path on a larger filesystem before starting the build. The default is `$HOME/bazel`. |
| Python cannot import a dependency | Activate `.venv` and install [requirements.txt](../requirements.txt) with that interpreter. |
| Demo folder already exists | Reuse its manifest, or choose a fresh output directory for `example.py`. |
| `BOOK` unset in a standalone test | Export it in the calling shell. Variables set inside `demo.sh` do not persist after it exits. |

Keep caches private and use trusted sources. See [SECURITY.md](../SECURITY.md).

## Optimized checked build

To use Rattle's O3 backend and keep the proof checks, run the following from
the project root. The optimized target disables compiler fallback.

```bash
HL_O3=1 ./demo.sh
export BOOK="$RATTLE_ROOT/rattle/bazel-bin/hl_replay/hl_replay.o3"
python3 benchmarks/run.py --book "$BOOK"
```

The default and O3 executables have different names. Both must pass the same
tests and match their respective verdicts. This flag changes the optimization
level. It does not add any new functional contracts. Use the default for routine
development and compare both for performance work.
