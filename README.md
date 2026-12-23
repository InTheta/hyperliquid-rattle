# hyperliquid-rattle

## Is Rattle faster than Rust?

**Yes for replay with two snapshots. No for a snapshot after every block.** On the same 12,234 historical BTC book changes, Rattle took **19% less time** with minimal output. Rust took **17% less time** with full output.

[![BTC replay of 12,234 changes. First and last snapshots only, Rattle 13.44 ms versus Rust 16.59 ms. All 314 snapshots, Rattle 125.44 ms versus Rust 104.01 ms.](docs/charts/btc-replay.png)](docs/BENCHMARKS.md#is-rattle-faster-than-rust)

### Executive summary

We wanted to know whether we could prove a rule in our Hyperliquid order book and still get Rust-like performance. We built the L4 order queue and L2 price aggregates in [Anthropic’s Rattle](https://github.com/anthropics/rattle), then compiled the same algorithm with optimized Rust after removing the annotations.

- **Output changed the winner.** With just the opening and closing books, Rattle won 52 of 60 paired runs. With 314 snapshots, Rust won all 15. The latter produced 891 MB of output. Both programs wrote to the null device. These timings include startup and serialization and say little about live trading latency.
- **Correctness was the reason to try it.** The checked build proves a fill equals the smaller of the maker and taker quantities. We deliberately broke that rule and the checker rejected it. The [proof covers this rule](VERIFICATION.md), while a separate historical replay checked agreement with our Rust reference across 141,337 BTC blocks.
- **Our take.** We’d keep Rust for frequent snapshots and quick iteration. We’d try Rattle for a small critical function where a wrong answer is expensive and we can state exactly what the answer should be. For a real deployment, we’d first benchmark our actual checkpoint interval.

[Compare builds, memory and executable sizes](#rust-vs-rattle) · [Inspect the measurements](docs/BENCHMARKS.md) · [Run the demo](#see-an-order-move-through-the-queue)

**Offline research software · Apache-2.0 · x86-64 Linux.** The demo uses synthetic data and needs no wallet, API key or exchange connection. Hyperliquid and Anthropic are independent of this project.

[Build](docs/BUILD.md) · [Replay guide](docs/REPLAY.md) · [Benchmarks](docs/BENCHMARKS.md) · [Verification](VERIFICATION.md) · [Contribute](CONTRIBUTING.md)

## See an order move through the queue

The demo opens with two bids at 99. A third bid joins the queue **before** the second order, then cancels. The best price stays at 99, while its size changes from 3 to 3.5 and back to 3. This is why the replay checks queue priority as well as price totals.

### 1. Build and test

Start with the [first build instructions](docs/BUILD.md) if you need the pinned Rattle compiler. The initial compiler bootstrap can take several hours. With that compiler already built in a sibling `rattle` checkout, run from this repository’s root in Bash.

```bash
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
export RATTLE_ROOT="$(realpath ../rattle)"
./demo.sh
```

The script builds the replay executable, checks the theorem and verdict artifacts, then runs the synthetic fixtures, independent queue model, Z3 checks and integration tests. An intentional gap test may print a child process panic. Look for the final `OK` and a zero exit status.

### 2. Generate the three states and start the server

```bash
export BOOK="$RATTLE_ROOT/rattle/bazel-bin/hl_replay/hl_replay"
python3 example.py "$BOOK" demo-data
python3 replay_server.py demo-data/manifest.json
```

The example creates a new directory. To rerun the same recording, just restart the server. The listener binds to `127.0.0.1` and has no authentication. Keep it on loopback and use only trusted files. See [operating limits](SECURITY.md).

### 3. Read the L2 bid at each checkpoint

In a second terminal, from the same project root.

```bash
source .venv/bin/activate
python3 - <<'PY'
import json
from websockets.sync.client import connect

with connect("ws://127.0.0.1:8765/ws", proxy=None) as ws:
    sub = {"type": "l2Book", "coin": "DEMO"}
    ws.send(json.dumps({"method": "subscribe", "subscription": sub}))
    assert json.loads(ws.recv(timeout=5))["channel"] == "subscriptionResponse"
    for i in range(3):
        if i:
            ws.send('{"method":"next"}')
        book = json.loads(ws.recv(timeout=5))["data"]
        bid = book["levels"][0][0]
        print(bid["px"], bid["sz"], bid["n"])
PY
```

The columns show price, total size and order count.

```text
99 3 2
99 3.5 3
99 3 2
```

Stop the server with Ctrl+C. The [replay guide](docs/REPLAY.md) shows how to inspect L4 updates, load recordings and compare digests.

## What the checks establish

- **Rattle and AnTT** check the core safety verdict and the contract that a fill returns the smaller of maker and taker size.
- **Z3** checks properties of a separate transition model. The Python service and complete order handling semantics remain outside the functional proof.
- **Differential replay** compared 141,337 consecutive BTC block transitions against a Rust reference. The private recording and reference are excluded from this repository. The public tests compare against a synthetic FIFO model.

[Try the failing proof](VERIFICATION.md#reproduce-the-rejected-fill-rule) or read [verification scope](VERIFICATION.md) for the negative control and remaining proof gaps.

## Rust vs Rattle

[![Median rebuild time was 11.48 seconds for Rattle and 0.32 seconds for Rust. Stripped binaries were 183 and 379 KiB respectively.](docs/charts/build-costs.png)](docs/BENCHMARKS.md#build-and-size-measurements)

| Decision | Checked Rattle O3 | Optimized Rust |
|---|---|---|
| Save the first and last book | **13.44 ms** | 16.59 ms |
| Save every book | 125.44 ms | **104.01 ms** |
| Rebuild after a comment edit | 11.48 s with Bazel and proof checks | **0.32 s** with direct rustc |
| Executable, as built → stripped | 205 → **183 KiB**, static PIE | 3,842 → 379 KiB, dynamically linked |
| Peak process memory, full output | **9.375 MiB** | 10.875 MiB |
| Check the fill rule | Build checks a proof. Maintaining it adds work. | The control has overflow checks. It relies on tests for the fill rule. |
| Get started | [Compiler bootstrap](docs/BUILD.md) can take hours | The control only needs rustc once its source is generated |

Timings are medians. Memory comes from the earlier A/B series. The build tools perform different work and the binaries link differently. [Methods and raw data](docs/BENCHMARKS.md#build-and-size-measurements) explain the limits.

Run the [synthetic comparison](benchmarks/README.md) once you have built the project.

```bash
HL_O3=1 ./demo.sh
python3 benchmarks/run.py --book "$RATTLE_ROOT/rattle/bazel-bin/hl_replay/hl_replay.o3"
```

This compares two builds of the same algorithm using generated input. The historical tables also include an external Rust reference and use private recordings.

## Get involved

See [CONTRIBUTING.md](CONTRIBUTING.md) for development commands and review expectations. Report sensitive issues privately as described in [SECURITY.md](SECURITY.md).

Released under the [Apache License 2.0](LICENSE). See [NOTICE](NOTICE) for attribution.
