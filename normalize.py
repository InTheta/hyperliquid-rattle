"""Strict fixed point conversion for trusted node strings."""

import json
import re


def fixed(s):
    if not isinstance(s, str) or not re.fullmatch(r"[0-9]{1,12}(?:\.[0-9]{1,18})?", s):
        raise ValueError("invalid decimal")
    integer, _, fraction = s.partition(".")
    if fraction[8:].strip("0"):
        raise ValueError("precision exceeds 8 decimals")
    result = int(integer) * 100000000 + int(fraction[:8].ljust(8, "0"))
    if result > 2**64 - 1:
        raise ValueError("out of range")
    return result


def load(path):
    obj = json.loads(path.read_bytes())["data"]["Snapshot"]
    if len(obj["levels"]) != 2:
        raise ValueError("expected two sides")
    return obj


def rows(s):
    seen = set()
    for side, orders in enumerate(s["levels"]):
        for o in orders:
            if (
                o["coin"] != s["coin"]
                or o["side"] != "BA"[side]
                or o["isTrigger"]
                or o["oid"] in seen
            ):
                raise ValueError("invalid seed")
            seen.add(o["oid"])
            yield side, o["oid"], fixed(o["limitPx"]), fixed(o["sz"])
