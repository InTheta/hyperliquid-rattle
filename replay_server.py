"""Loopback-only replay server. Each client controls an independent historical cursor."""

import argparse
import asyncio
import json
import struct
from contextlib import ExitStack
from pathlib import Path

from websockets.asyncio.server import serve
from websockets.exceptions import ConnectionClosed

from views import depth, frames, l4, midpoint, price, trades

CHANNELS = {
    "l4Book",
    "l2Book",
    "bbo",
    "allMids",
    "feedHealth",
    "trades",
    "fills",
    "twap",
}
LIMIT = 32


def validate(sub, coins):
    if not isinstance(sub, dict):
        raise TypeError("subscription")
    kind = sub.get("type")
    if kind not in CHANNELS:
        raise ValueError("type")
    coin = sub.get("coin")
    keys = {"type"}
    if kind in ("l4Book", "l2Book", "bbo", "trades", "fills"):
        keys.add("coin")
        if (kind not in ("trades", "fills") or coin is not None) and coin not in coins:
            raise ValueError("coin")
    if kind == "twap":
        keys.add("user")
        if "user" in sub and (
            not isinstance(sub["user"], str) or not sub["user"].strip()
        ):
            raise ValueError("user")
    if kind == "l2Book":
        keys.update(["nSigFigs", "mantissa", "nLevels"])
        depth(
            ((), ()), sub.get("nLevels", 20), sub.get("nSigFigs"), sub.get("mantissa")
        )
    if kind == "l4Book":
        keys.add("nLevels")
        n = sub.get("nLevels", 64)
        if type(n) != int or not 0 <= n <= 5000:
            raise ValueError("nLevels")
    if set(sub) - keys:
        raise ValueError("unknown option")
    return kind, coin


def changes(stream, height):
    events = []
    while True:
        raw = stream.read(48)
        if len(raw) != 48:
            raise ValueError("missing input checkpoint")
        op, s, oid, p, q, x = struct.unpack("<6Q", raw)
        if op == 4:
            if oid != height:
                raise ValueError("mismatched context")
            return events
        if op == 0:
            continue
        if op not in (1, 2, 3) or s > 1:
            raise ValueError("input event")
        action = (
            {"new": {"sz": price(q), **({"insertBefore": x} if x else {})}}
            if op == 1
            else {"update": {"origSz": price(x), "newSz": price(q)}}
            if op == 2
            else "remove"
        )
        events.append(
            {"oid": oid, "side": "BA"[s], "px": price(p), "raw_book_diff": action}
        )


class Cursor:
    def __init__(self, config, stack):
        self.books = {}
        self.context = {}
        self.sources = {}
        self.status = "initializing"
        for coin, item in config.items():

            def read(key, item=item):
                return stack.enter_context(open(item[key], "rb"))

            self.sources[coin] = (
                frames(read("output")),
                read("input") if "input" in item else None,
                read("events") if "events" in item else None,
            )
        self.advance()

    def advance(self):
        books = {}
        context = {}
        for coin, (stream, wire, sidecar) in self.sources.items():
            frame = next(stream, None)
            if frame is None:
                if (wire and wire.read(1)) or (sidecar and sidecar.read(1)):
                    raise ValueError("trailing events")
                continue
            books[coin] = frame
            data = (
                json.loads(sidecar.readline()) if sidecar else {"height": frame.height}
            )
            if data["height"] != frame.height:
                raise ValueError("sidecar height")
            if wire:
                data["diffs"] = changes(wire, frame.height)
            if wire:
                current = self.context.get(coin, {}).get("metadata", {}).copy()
                current.update(data.get("metadata", {}))
                by_id = {
                    event["order"]["oid"]: event
                    for event in data.get("order_statuses", [])
                    if event["order"]["coin"] == coin
                }
                for change in data["diffs"]:
                    oid = change["oid"]
                    key = str(oid)
                    if change["raw_book_diff"] == "remove":
                        current.pop(key, None)
                    elif "new" in change["raw_book_diff"]:
                        current.pop(key, None)
                        if oid in by_id:
                            event = by_id[oid]
                            current[key] = {**event["order"], "user": event["user"]}
                if current:
                    active = {str(o[1]) for q in frame.orders for o in q}
                    data["metadata"] = {k: v for k, v in current.items() if k in active}
            context[coin] = data
        if not books:
            self.status = "end"
            return False
        if (
            len(books) != len(self.sources)
            or len({v.height for v in books.values()}) != 1
        ):
            raise ValueError("unaligned markets")
        self.books, self.context = books, context
        self.status = "replay"
        return True

    def project(self, sub, initial=False):
        kind, c = validate(sub, self.books)
        ctx = self.context.get(c, {})
        common = {"coin": c, "time": ctx.get("time")}
        if kind == "feedHealth":
            return {
                "status": self.status,
                "heights": {k: v.height for k, v in self.books.items()},
                "live": False,
                "failoverRecommended": True,
            }
        if kind == "allMids":
            return {
                "mids": {
                    k: midpoint(v)
                    for k, v in self.books.items()
                    if midpoint(v) is not None
                }
            }
        if kind in ("fills", "trades", "twap"):
            out = []
            for coin, data in self.context.items():
                if c and c != coin:
                    continue
                if kind == "twap":
                    out.extend(
                        t
                        for t in data.get("twap", [])
                        if not sub.get("user") or t["user"] == sub["user"]
                    )
                else:
                    fills = [f for f in data.get("fills", []) if f["coin"] == coin]
                    out.extend(trades(fills) if kind == "trades" else fills)
            return out
        frame = self.books[c]
        if kind == "l2Book":
            return {
                **common,
                "levels": depth(
                    frame.levels,
                    sub.get("nLevels", 20),
                    sub.get("nSigFigs"),
                    sub.get("mantissa"),
                ),
            }
        if kind == "bbo":
            if midpoint(frame) is None:
                return None
            b, a = [x[0] for x in frame.levels]
            return {
                **common,
                "bid_px": price(b[1]),
                "bid_sz": price(b[2]),
                "ask_px": price(a[1]),
                "ask_sz": price(a[2]),
            }
        if not initial and "diffs" in ctx and sub.get("nLevels", 64) == 0:
            return {
                "Updates": {
                    **common,
                    "height": frame.height,
                    "book_diffs": [{**e, "coin": c} for e in ctx["diffs"]],
                    "order_statuses": ctx.get("order_statuses", []),
                }
            }
        return {
            "Snapshot": {
                **common,
                "height": frame.height,
                "levels": l4(frame, c, sub.get("nLevels", 64), ctx.get("metadata")),
            }
        }


async def handle(ws, config):
    async def send(name, data):
        raw = await asyncio.to_thread(
            json.dumps,
            {"channel": name, "data": data},
            separators=(",", ":"),
            allow_nan=False,
        )
        if len(raw) > 64_000_000:
            raise ValueError("response size")
        await asyncio.wait_for(ws.send(raw), 5)

    try:
        if ws.request.path != "/ws":
            return await ws.close(1008, "/ws only")
        with ExitStack() as stack:
            cursor = await asyncio.to_thread(Cursor, config, stack)
            if not cursor.books:
                raise ValueError("empty replay")
            subs = {}
            while True:
                raw = await asyncio.wait_for(ws.recv(), 60)
                try:
                    req = json.loads(raw)
                    method = req["method"]
                    if method == "next":
                        targets = list(subs.values())
                    elif method in ("subscribe", "unsubscribe"):
                        sub = req["subscription"]
                        if (
                            "n_levels" in sub
                            and sub.get("type") == "l4Book"
                            and "nLevels" not in sub
                        ):
                            sub["nLevels"] = sub.pop("n_levels")
                        kind, c = validate(sub, cursor.books)
                        key = (
                            (kind, c)
                            if kind == "l4Book"
                            else json.dumps(sub, sort_keys=True)
                        )
                        if method == "subscribe":
                            if key not in subs and len(subs) >= LIMIT:
                                raise ValueError("subscription limit")
                            subs[key] = sub
                            targets = [sub]
                        else:
                            subs.pop(key, None)
                            targets = []
                        await send("subscriptionResponse", req)
                    else:
                        raise ValueError("method")
                except (
                    TypeError,
                    ValueError,
                    KeyError,
                    AttributeError,
                    RecursionError,
                ):
                    await send("error", "invalid request")
                    continue
                if method == "next" and not await asyncio.to_thread(cursor.advance):
                    await send("feedHealth", cursor.project({"type": "feedHealth"}))
                    break
                for sub in targets:
                    payload = await asyncio.to_thread(
                        cursor.project, sub, method == "subscribe"
                    )
                    await send(sub["type"], payload)
    except ConnectionClosed:
        pass
    except (ValueError, TypeError, KeyError, TimeoutError, OSError, struct.error):
        await ws.close(1011, "replay invalid or stalled")


async def run(config, port):
    slots = asyncio.Semaphore(4)

    async def dispatch(ws):
        if slots.locked():
            return await ws.close(1013, "busy")
        async with slots:
            await handle(ws, config)

    async with serve(
        dispatch,
        "127.0.0.1",
        port,
        origins=[None],
        max_size=4096,
        max_queue=4,
        compression=None,
    ) as server:
        await server.serve_forever()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    asyncio.run(run(json.loads(args.manifest.read_text()), args.port))
