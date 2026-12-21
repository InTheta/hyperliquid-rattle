"""Build a contiguous single-market input from archived node hours."""

import gzip
import json
import os
import struct
import sys
import tempfile
import time
from collections import Counter
from pathlib import Path

import orjson

from normalize import fixed, load, rows


def encode(start, paths, out):
    """Publish only after the complete input and summary are valid."""
    summary = out.with_suffix(".json")
    if summary == out:
        raise ValueError("use an extensionless binary path, e.g. input")
    for dest in (out, summary):
        if dest.exists():
            raise FileExistsError(dest)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        candidate = Path(tmp) / "input"
        _encode(start, paths, candidate)
        os.link(candidate.with_suffix(".json"), summary)
        try:
            os.link(candidate, out)
        except OSError:
            if summary.samefile(candidate.with_suffix(".json")):
                summary.unlink()
            raise


def _encode(start, paths, out):
    a = load(start)
    h = a["height"]
    coin = a["coin"]
    counts = Counter()
    prev = None
    first = None
    fmt = struct.Struct("<6Q")
    with out.open("xb") as f:
        for s, oid, p, q in rows(a):
            f.write(fmt.pack(0, s, oid, p, q, 0))
        f.write(fmt.pack(4, 0, h, 0, 0, 0))
        for path in paths:
            deadline = time.monotonic() + 600
            while not path.exists():
                if time.monotonic() > deadline:
                    raise TimeoutError(path)
                time.sleep(2)
            with gzip.open(path, "rb") as stream:
                for line in stream:
                    b = orjson.loads(line)
                    k = b["block_number"]
                    if k <= a["height"] and h == a["height"]:
                        continue
                    if k != h + 1:
                        raise ValueError((h, k))
                    h = k
                    if not first:
                        first = b["block_time"]
                    prev = b["block_time"]
                    for e in b["events"]:
                        if e["coin"] != coin:
                            continue
                        diff = e["raw_book_diff"]
                        side = "BA".index(e["side"])
                        oid, p = e["oid"], fixed(e["px"])
                        if diff == "remove":
                            op, q, x = 3, 0, 0
                        elif "new" in diff:
                            v = diff["new"]
                            op, q, x = 1, fixed(v["sz"]), v.get("insertBefore") or 0
                            counts["anchors"] += int(x != 0)
                        else:
                            v = diff["update"]
                            op, q, x = 2, fixed(v["newSz"]), fixed(v["origSz"])
                        f.write(fmt.pack(op, side, oid, p, q, x))
                        counts[["seed", "new", "update", "remove"][op]] += 1
                    f.write(fmt.pack(4, 0, h, 0, 0, 0))
            print(path.name, h, prev, counts, flush=True)
    if h == a["height"]:
        raise ValueError("empty interval")
    out.with_suffix(".json").write_text(
        json.dumps(
            {
                "coin": coin,
                "start": a["height"],
                "end": h,
                "first": first,
                "last": prev,
                "counts": counts,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    encode(Path(sys.argv[1]), list(map(Path, sys.argv[3:])), Path(sys.argv[2]))
