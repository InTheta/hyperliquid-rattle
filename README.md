# hyperliquid-rattle

Replay Hyperliquid order book changes with a checked Rattle executable. Inspect the order of individual bids and asks (L4), aggregate size and order count by price (L2), or step through a recording over a local WebSocket.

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

Read [verification scope](VERIFICATION.md) for the negative control and remaining proof gaps.

## Performance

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

[![Median time for the same queue design compiled in three ways](docs/charts/same-design.svg)](docs/BENCHMARKS.md)

The two-snapshot test includes startup and seeding. The full-output test
adds repeated aggregation, serialization and writes. The ranking changes
when output volume changes. A proof of fill size gives no guarantee about
execution speed.

See the [timings, memory charts and raw data](docs/BENCHMARKS.md).
Run the [synthetic comparison](benchmarks/README.md) once you have built the project.

```bash
HL_O3=1 ./demo.sh
python3 benchmarks/run.py --book "$RATTLE_ROOT/rattle/bazel-bin/hl_replay/hl_replay.o3"
```

This compares two builds of the same algorithm using generated input. The historical tables also include an external Rust reference and use private recordings.

## Get involved

See [CONTRIBUTING.md](CONTRIBUTING.md) for development commands and review expectations. Report sensitive issues privately as described in [SECURITY.md](SECURITY.md).

Released under the [Apache License 2.0](LICENSE). See [NOTICE](NOTICE) for attribution.
