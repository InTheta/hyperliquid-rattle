# Contributing to hyperliquid-rattle

A small reproducible failure is a good first contribution. A synthetic sequence that demonstrates a queue ordering bug is more useful than a private recording. Read [SECURITY.md](SECURITY.md) before sharing any data.

## Set up

Fork the project, clone your fork and follow the [build guide](docs/BUILD.md) in that checkout. Keep a dedicated Rattle checkout at the pinned revision. Work on a topic branch from the latest `main`.

```bash
git switch -c fix/queue-priority
source .venv/bin/activate
export RATTLE_ROOT="$(realpath ../rattle)"
export BOOK="$RATTLE_ROOT/rattle/bazel-bin/hl_replay/hl_replay"
```

## Choose where to change the behavior

| Change | Source and regression coverage |
|---|---|
| Queue order, fills, resize or cancellation | [book.rt](book.rt), [cases.py](cases.py), [model.py](model.py) |
| Fill contract or proof | [specs/Lib.antt](specs/Lib.antt), [proofs/Lib.antt](proofs/Lib.antt), [verification scope](VERIFICATION.md) |
| Transition model | [invariants.py](invariants.py). Check that assumptions remain satisfiable. |
| Capture conversion | [normalize.py](normalize.py), [historical.py](historical.py), [events.py](events.py), [test_historical.py](test_historical.py) |
| Output validation or WebSocket behavior | [replay.py](replay.py), [views.py](views.py), [replay_server.py](replay_server.py), [test_views.py](test_views.py) |
| Performance | [Synthetic runner](benchmarks/README.md), [historical methodology](docs/BENCHMARKS.md) |

For behavior changes, write a failing case first. Keep the Python FIFO model independent of the Rattle implementation. For example, an insertion between two makers should check their exact ID order as well as aggregate size. For malformed input, test what happens to any partially written output.

## Run the checks

Run from the repository root after setup. Rebuild after any change to Rattle code or proofs. Keep Python assertions enabled.

```bash
./verify-rattle.sh
python3 cases.py "$BOOK"
python3 model.py "$BOOK"
python3 invariants.py
python3 -m unittest -v test_views test_historical
```

Use `./demo.sh` for the complete sequence. It also disables core dumps for the deliberate rejection tests. Keep the checked build in the review path. Document any changed proof assumptions, the affected functions and a negative control where feasible.

For performance work, run `python3 benchmarks/run.py` before and after the change on the same host. Include build flags, toolchain versions, seed, trial count, output parity and raw measurements. Separate synthetic results from historical replay, and compiler comparisons from algorithm changes.

## Send a pull request

- Describe the problem, the smallest reproducer, the expected result and the observed behavior.
- Keep the change focused. Include regression tests and update the [replay guide](docs/REPLAY.md) if the protocol changes.
- List commands run, failures and anything left untested. For changes to the proof boundary, explain what is now guaranteed.
- Check `git status --short`, `git diff --cached --stat` and `git diff --cached --check` before committing. Exclude recordings, private account identifiers, credentials, compiler outputs, cache directories and generated demo files.
- Preserve [Apache-2.0 licensing](LICENSE) and [attribution](NOTICE). Identify the source and licence of any third-party material.

For documentation-only changes, check relative links and run changed examples. State which examples you tried.
