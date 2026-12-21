# hyperliquid-rattle

[![BTC replay of 12,234 changes. First and last snapshots only, Rattle 13.44 ms versus Rust 16.59 ms. All 314 snapshots, Rattle 125.44 ms versus Rust 104.01 ms.](docs/charts/btc-replay.png)](docs/BENCHMARKS.md#snapshot-serialization-experiment)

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

[Try the failing proof](VERIFICATION.md#reproduce-the-rejected-fill-rule) or read [verification scope](VERIFICATION.md) for the negative control and remaining proof gaps.

## Performance

**Reusing one output buffer cut checked Rattle’s full snapshot time by 59–63%.**
The matching rules and wire format stayed the same. Each pass through a price
level now writes its orders and adds their sizes together. Only the populated
part of the buffer goes to stdout.

[![Median full snapshot times in three paired comparisons](docs/charts/snapshot.svg)](docs/BENCHMARKS.md)

| If you care most about… | What the measurements support |
|---|---|
| Full snapshots after every block | Rust compiling the new algorithm had the lowest median in all three series. In the follow-up it took 104 ms versus 125 ms for checked Rattle O3. |
| Processing changes with little output | Checked Rattle O3 had a lower median than same-design Rust in all three series. The effect of buffer reuse alone varied across runs. |
| Memory | Reuse raised Rattle’s median peak RSS from 9 to 9.375 MiB. Same-design Rust used 10.875 MiB in these runs. |
| A checked fill rule | The Rattle build verifies that the fill size equals the smaller available quantity. This contract makes no timing guarantee. |

These are batch replays on a shared host. For live trading latency or capacity,
the results are inconclusive. See [methods, timings and raw data](docs/BENCHMARKS.md).

Run the [synthetic comparison](benchmarks/README.md) once you have built the project.

```bash
HL_O3=1 ./demo.sh
python3 benchmarks/run.py --book "$RATTLE_ROOT/rattle/bazel-bin/hl_replay/hl_replay.o3"
```

This compares two builds of the same algorithm using generated input. The historical tables also include an external Rust reference and use private recordings.

## Get involved

See [CONTRIBUTING.md](CONTRIBUTING.md) for development commands and review expectations. Report sensitive issues privately as described in [SECURITY.md](SECURITY.md).

Released under the [Apache License 2.0](LICENSE). See [NOTICE](NOTICE) for attribution.
