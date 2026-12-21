# hyperliquid-rattle

An Apache-2.0 research project for replaying historical order books. A Rattle
core maintains price-time priority and full L4 queues, then derives L2 totals.
A Python adapter validates binary output and exposes local replay views over
WebSockets. The included examples are synthetic. No exchange connection or keys
are required.

This project is independent of Hyperliquid and Anthropic. It is intended for
offline experiments. Read [verification scope](VERIFICATION.md) and
[operating limits](SECURITY.md) before use.

## Build and check

Use x86-64 Linux with AVX2, Python 3.12, Bash, Git, rustup, GCC and Bazel 9.3.1.
Use a dedicated [Rattle compiler checkout](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/README.md).
Follow the compiler's prerequisites and allow several hours and at least 32 GiB
of RAM for the first bootstrap. From the root of this project run

```sh
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
git clone https://github.com/anthropics/rattle.git ../rattle
export RATTLE_ROOT="$(realpath ../rattle)"
git -C "$RATTLE_ROOT" checkout --detach 3237c1496bb7566637d2bacf51c67d8c984d4e56
(cd "$RATTLE_ROOT/antt" && rustup target add x86_64-unknown-linux-musl)
(cd "$RATTLE_ROOT/rattle" && ./bootstrap.sh)
./demo.sh
```

If the compiler is already bootstrapped, set RATTLE_ROOT and run the final
command after installing the dependencies. The build creates a generated
hl_replay package inside the compiler checkout. It compiles the safety verdict
and fill contract before running tests. The synthetic differential model checks
1,000 order book states. The suite includes negative tests that intentionally
trigger panic diagnostics in child processes.

## Try an interactive replay

```sh
export BOOK="$RATTLE_ROOT/rattle/bazel-bin/hl_replay/hl_replay"
python3 example.py "$BOOK" demo-data
python3 replay_server.py demo-data/manifest.json
```

In a second terminal with the same environment, request a snapshot and advance
one block.

```python
import json
from websockets.sync.client import connect

with connect("ws://127.0.0.1:8765/ws", proxy=None) as ws:
    ws.send(json.dumps({"method":"subscribe","subscription":{"type":"l2Book","coin":"DEMO"}}))
    print(ws.recv())  # acknowledgement
    print(ws.recv())  # opening levels
    ws.send('{"method":"next"}')
    print(ws.recv())
```

Each connection has its own cursor. Use unsubscribe with the same subscription.
Clients send next to advance all aligned markets one block. At EOF the server
sends a replay-end health message and closes. Idle sessions time out in 60 seconds.
This local protocol intentionally differs from live streaming APIs.

| Subscription | Parameters and behavior |
|---|---|
| l2Book | coin, optional nLevels from 0 to 100, nSigFigs 2–5, optional mantissa 2 or 5 at five digits |
| l4Book | coin, optional nLevels or n_levels up to 5,000 orders per side. Zero selects full depth and subsequent raw updates when input is present. Capped subscriptions get refreshed snapshots |
| bbo | coin, best bid and ask or null for missing liquidity |
| allMids | midpoint strings for two-sided markets |
| feedHealth | historical cursor status and heights. Always labels playback as non-live |
| fills | optional coin filter over recorded fills |
| trades | optional coin filter over compatible pairs of fills |
| twap | optional user filter over recorded statuses |

Missing sidecar data yields empty event lists, unknown metadata and null times.
There is no inference of fills from a change in displayed size. Timestamps,
account attributes and event completeness depend on the supplied recordings.

## Own historical data

Use only trusted, authorized data. historical.py takes a full l4Book WebSocket
snapshot, a new binary destination and consecutive gzip JSONL raw book diff
files. It writes a single market's normalized input and a summary. events.py
expects a snapshot, three gzip streams (fills, TWAP statuses, order statuses)
already aligned with the snapshot height, and a new JSONL destination.

```sh
python3 historical.py start.json input hour1.gz hour2.gz
python3 replay.py "$BOOK" input output
python3 events.py start.json fills.gz twap.gz statuses.gz events
```

Use short segments. The replay wrapper limits input to 64 MiB, output to 8 GiB,
address space to 4 GiB and runtime to 180 seconds. It checks every output frame
before publishing a new file. For multiple markets supply a manifest mapping
symbol to output, optional input and optional events files. Examples of paths
are relative to the working directory. All symbols must have identical heights.
Use matched files from the same capture. Keep account data private.

```json
{"DEMO":{"output":"output","input":"input","events":"events"}}
```

## Wire format

An input row is six little-endian u64 values giving opcode, side (bid 0 or ask 1),
order ID, price, size and auxiliary value. Price and size use units of 10^-8.
Seed (0) queues are best first. Checkpoint (4) carries a positive, consecutive
height in the ID field. Add (1) accepts an optional priority anchor ID. Resize
(2) requires the prior quantity. Remove (3) uses ID, side and price. The last
record must be a checkpoint.

Output contains bids then asks at each checkpoint. A four-u64 header gives
height, side, order count and level count. Ordered L4 rows give side, ID, price
and size. L2 rows give side, price, aggregate size and count. See model.py
for an independent producer of expected rows.

Licensed under [Apache License 2.0](LICENSE). See [NOTICE](NOTICE).

## Multi-hour comparison

For large pre-normalized captures, use the read-only digest tool instead of
materializing every full-depth snapshot on disk.

```sh
python3 audit.py "$BOOK" input
```

The input may be up to 512 MiB and is held in memory by the child. The tool
checks the heights and shape of the output stream and reports totals and
SHA-256 values for windows of 5,000 transitions. Adjacent windows share one
boundary state. Use the same seed and the same sequence of changes with an
independent implementation to compare hashes. A digest alone is not a
correctness check. The command only prints its report after successful EOF.
