# Replay guide

Start with the [build guide](BUILD.md) and export `BOOK` in the current shell. The checked executable consumes a binary input on stdin and emits a full two-sided state on stdout at each checkpoint. Use [replay.py](../replay.py) to validate that stream before exposing it to a client.

## Follow a synthetic order

The [demo](../README.md#2-generate-the-three-states-and-start-the-server) creates three checkpoints. At height 11, order 4 arrives with `insertBefore: 2`. It rests behind order 1 and ahead of order 2 at the same price. A client looking only at the best price misses the change.

| Height | Bid IDs in priority order | Total at 99 | Total at 100 on the ask |
|---:|---|---:|---:|
| 10 | 1, 2 | 3 | 3 |
| 11 | 1, 4, 2 | 3.5 | 2.5 |
| 12 | 1, 2 | 3 | 2.5 |

With the server running, open a second terminal at the project root. This example requests a full opening snapshot followed by updates.

```bash
source .venv/bin/activate
python3 - <<'PY'
import json
from websockets.sync.client import connect

with connect("ws://127.0.0.1:8765/ws", proxy=None) as ws:
    sub = {"type": "l4Book", "coin": "DEMO", "nLevels": 0}
    ws.send(json.dumps({"method": "subscribe", "subscription": sub}))
    assert json.loads(ws.recv(timeout=5))["channel"] == "subscriptionResponse"
    snap = json.loads(ws.recv(timeout=5))["data"]["Snapshot"]
    print(snap["height"], [o["oid"] for o in snap["levels"][0]])
    for _ in range(2):
        ws.send('{"method":"next"}')
        update = json.loads(ws.recv(timeout=5))["data"]["Updates"]
        print(update["height"], update["book_diffs"])
PY
```

Expect `10 [1, 2]`, then an insertion and resize at 11, followed by removal of order 4 at 12. Set `nLevels` to a positive number to receive refreshed snapshots instead. In that mode read `Snapshot` at every height.

## Local protocol

Connect a non-browser client to `ws://127.0.0.1:8765/ws`. Supply `--port` to [replay_server.py](../replay_server.py) for an alternative local port. The server accepts connections without an Origin header. It has no authentication. Use synthetic files on shared hosts.

Each connection starts at the opening checkpoint and advances independently. A subscription receives an acknowledgement and its current view. Send `{"method":"next"}` to advance all markets once and receive each subscribed view. Send `unsubscribe` with the previous subscription object to stop receiving that view. A new L4 subscription replaces the old one for the same market.

| Type | Options and response |
|---|---|
| `l2Book` | Required `coin`. `nLevels` defaults to 20, range 0–100. Zero returns empty sides. `nSigFigs` accepts 2–5. At five digits `mantissa` can be 2 or 5. Bids round down, asks round up. |
| `l4Book` | Required `coin`. `nLevels` or `n_levels` defaults to 64, capped at 5,000 orders per side. Zero means full depth and enables subsequent raw updates when the input is present. |
| `bbo` | Required `coin`. Best bid and ask prices and sizes, or null for a one-sided market. |
| `allMids` | Midpoint strings for all two-sided markets. |
| `feedHealth` | Cursor heights and status. Historical sessions report `live: false` and `failoverRecommended: true`. |
| `fills` | Recorded fills, optionally filtered by `coin`. |
| `trades` | Trades derived from matching buy/sell fill pairs, optionally filtered by `coin`. Incomplete pairs are skipped. |
| `twap` | Recorded time-weighted order statuses, optionally filtered by `user`. |

After the last checkpoint, another `next` yields an end-of-replay health message and closes the connection. Idle clients time out in 60 seconds. A gap or invalid frame ends playback. Reconnect with validated, aligned files. The local protocol is client-paced and does not provide live exchange connectivity.

## Normalize your own data

Use a fresh, private folder outside the source tree. Work with trusted, authorized recordings. Every market needs a full `l4Book` snapshot and chronologically ordered gzipped JSONL raw book diffs. The snapshot must carry `data.Snapshot` with `coin`, `height` and both `levels` arrays, best order first. Exclude trigger orders. Keep decimal prices and quantities as strings with at most eight significant fractional places.

Each diff line must contain `block_number`, `block_time` and `events`. Include every block after the opening height, even if its event list is empty for this market. The converter skips initial blocks at or before the snapshot height. A gap or duplicate after replay begins fails conversion.

For example, place `start.json`, `hour1.gz` and `hour2.gz` in a new sibling folder called `recording`. Run the following from the project root.

```bash
umask 077
python3 historical.py ../recording/start.json ../recording/input \
    ../recording/hour1.gz ../recording/hour2.gz
python3 audit.py "$BOOK" ../recording/input
```

[historical.py](../historical.py) writes binary `input` and summary `input.json`. Choose an extensionless binary path. The converter refuses existing paths and a .json binary destination. It checks continuity before publishing either file. For short recordings, generate the replayable frames.

```bash
python3 replay.py "$BOOK" ../recording/input ../recording/output
```

[replay.py](../replay.py) requires a new output path. It checks exit status, order IDs, priority by price, crossed books, continuity, frame lengths and level totals before publishing by hard link. It limits input to 64 MiB, output to 8 GiB, address space to 4 GiB and runtime to 180 seconds. Limit the recording duration to fit these bounds.

### Optional companion events

To supply timestamps, opening metadata, fills, TWAP and order statuses, pass three gzip JSONL feeds in the order below. Each feed must include the opening block itself and one aligned record for every subsequent block. Block numbers and times must agree.

```bash
python3 events.py ../recording/start.json ../recording/fills.gz \
    ../recording/twap.gz ../recording/statuses.gz ../recording/events
```

Save a manifest as `../recording/manifest.json`. Replace `BTC` with the symbol in your recording. Omit the `events` property if you skipped the previous command.

```json
{
  "BTC": {
    "output": "../recording/output",
    "input": "../recording/input",
    "events": "../recording/events"
  }
}
```

```bash
python3 replay_server.py ../recording/manifest.json
```

Relative paths resolve from the server’s working directory. `output` is required. Without `input`, L4 uses snapshots. Without `events`, times are null, metadata may be unknown and the event channels return empty lists. For multiple markets add an entry per symbol with identical checkpoint heights. Keep real account data out of commits, screenshots and issues.

## Audit without saving every state

[audit.py](../audit.py) accepts up to 512 MiB of normalized input. The child reads the entire input into memory. The tool streams output, checks checkpoint heights and frame shape, and prints row counts and SHA-256 hashes only on successful completion. Digest windows span 5,000 transitions, sharing one boundary state. Compare against an independent implementation using the same input, encoding and window boundaries. A digest by itself does not establish correctness.

## Binary record reference

All fields are unsigned 64-bit little-endian integers. Prices and quantities use units of 10⁻⁸. Side 0 means bid and 1 means ask. Input records are 48 bytes in the order `opcode, side, id, price, quantity, auxiliary`.

| Opcode | ID | Price and quantity | Auxiliary |
|---:|---|---|---|
| 0 seed | Order ID | Resting price and size | 0 |
| 1 add | New order ID | Limit and size | Insert before this ID at the same price and side, or 0 for regular priority |
| 2 resize | Existing ID | Price and new size | Previous size |
| 3 remove | Existing ID | Price, then 0 | 0 |
| 4 checkpoint | Block height | Both 0 | 0 |

Use side 0 for checkpoints. Place all seed rows before the opening checkpoint, with highest-priority orders first on each side. Heights start positive and advance by one. End with a checkpoint.

At each checkpoint, output contains the bid side followed by the ask side. Every record is 32 bytes. For each side, decode one header followed by exactly the specified number of L4 rows and then L2 rows.

| Record | Four fields |
|---|---|
| Header | Height, side, order count, level count |
| L4 | Side, order ID, price, quantity |
| L2 | Side, price, total quantity, order count |

See [model.py](../model.py) for a reference encoder and [views.py](../views.py) for the frame validator.
