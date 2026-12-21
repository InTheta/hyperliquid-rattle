"""Validated full-depth frames and read-only projections over Rattle output."""

import struct
from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal
from itertools import groupby

ROW = struct.Struct("<4Q")
MAX = (1 << 64) - 1
LIMIT = 500_000


def price(x):
    return format(Decimal(x).scaleb(-8), "f").rstrip("0").rstrip(".") or "0"


def take(f, n):
    b = f.read(n)
    if len(b) != n:
        raise ValueError("truncated frame")
    return b


@dataclass(frozen=True)
class Frame:
    height: int
    orders: tuple
    levels: tuple


def frames(f):
    last = None
    while True:
        header = f.read(32)
        if not header:
            return
        seen = set()
        orders = []
        levels = []
        for side in range(2):
            if side:
                header = take(f, 32)
            if len(header) != 32:
                raise ValueError("incomplete header")
            h, s, n, m = ROW.unpack(header)
            if side == 0:
                if h == 0 or (last is not None and h != last + 1):
                    raise ValueError("gap or duplicate")
                last = h
            if h != last or s != side or not m <= n <= LIMIT:
                raise ValueError("invalid side header")
            queue = tuple(ROW.iter_unpack(take(f, 32 * n)))
            depth = tuple(ROW.iter_unpack(take(f, 32 * m)))
            calculated = []
            for px, group in groupby(queue, key=lambda x: x[2]):
                if calculated and (px > calculated[-1][1]) != (side == 1):
                    raise ValueError("price order")
                qty = count = 0
                for actual, oid, _, sz in group:
                    if actual != side or not oid or oid in seen:
                        raise ValueError("order identity")
                    seen.add(oid)
                    qty += sz
                    count += 1
                calculated.append((side, px, qty, count))
            if tuple(calculated) != depth:
                raise ValueError("L2 mismatch")
            orders.append(queue)
            levels.append(depth)
        if levels[0] and levels[1] and levels[0][0][1] >= levels[1][0][1]:
            raise ValueError("crossed")
        yield Frame(last, tuple(orders), tuple(levels))


def bucket(px, side, digits, mantissa):
    if digits is None:
        return px
    step = 10 ** max(0, len(str(px)) - digits) * (mantissa or 1)
    rounded = ((px + step - 1 if side else px) // step) * step
    if rounded > MAX:
        raise ValueError("bucket overflow")
    return rounded


def depth(levels, limit=20, digits=None, mantissa=None):
    if type(limit) != int or not 0 <= limit <= 100:
        raise ValueError("depth")
    if digits is not None and (type(digits) != int or not 2 <= digits <= 5):
        raise ValueError("digits")
    if mantissa is not None and (
        digits != 5 or type(mantissa) != int or mantissa not in (2, 5)
    ):
        raise ValueError("mantissa")
    result = []
    for side, rows in enumerate(levels):
        out = []
        for _, px, qty, count in rows:
            if not out or (px > out[-1][0] if side else px < out[-1][0]):
                if len(out) == limit:
                    break
                out.append([bucket(px, side, digits, mantissa), 0, 0])
            out[-1][1] += qty
            out[-1][2] += count
            if out[-1][1] > MAX:
                raise ValueError("level overflow")
        result.append([{"px": price(p), "sz": price(q), "n": n} for p, q, n in out])
    return result


def l4(frame, coin, limit=64, metadata=None):
    if type(limit) != int or not 0 <= limit <= 5000:
        raise ValueError("depth")
    metadata = metadata or {}
    result = []
    for s, queue in enumerate(frame.orders):
        out = []
        for i, (_, level) in enumerate(groupby(queue, key=lambda o: o[2])):
            if limit and i >= limit:
                break
            for _, oid, px, q in level:
                if limit and len(out) >= limit:
                    break
                attrs = metadata.get(str(oid), {})
                out.append(
                    {
                        **attrs,
                        "oid": oid,
                        "coin": coin,
                        "side": "BA"[s],
                        "limitPx": price(px),
                        "sz": price(q),
                        "metadataKnown": bool(attrs),
                    }
                )
        result.append(out)
    return result


def midpoint(frame):
    b, a = frame.levels
    if b and a:
        return price(Decimal(b[0][1] + a[0][1]) / 2)
    return None


def trades(fills):
    groups = defaultdict(list)
    for f in fills:
        groups[(f["coin"], f["tid"])].append(f)
    for pair in groups.values():
        if len(pair) != 2 or {f["side"] for f in pair} != {"A", "B"}:
            continue
        ask, bid = sorted(pair, key=lambda f: f["side"])
        if any(ask[k] != bid[k] for k in ("px", "sz", "hash", "time")):
            continue
        if ask["crossed"] == bid["crossed"]:
            continue
        yield {
            **{k: ask[k] for k in ("coin", "tid", "px", "sz", "hash", "time")},
            "side": "A" if ask["crossed"] else "B",
            "users": [bid["user"], ask["user"]],
        }
