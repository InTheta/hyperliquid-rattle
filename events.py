"""Align trusted historical node feeds without manufacturing missing fields."""

import gzip
import json
import sys
from contextlib import ExitStack
from datetime import UTC, datetime
from pathlib import Path


def twap_events(batch, coin):
    return [
        {"user": item["state"]["user"], "data": item}
        for item in batch["events"]
        if item["state"]["coin"] == coin
    ]


def convert(coin, start, paths, out):
    with ExitStack() as stack:
        sources = [stack.enter_context(gzip.open(path, "rb")) for path in paths]
        previous = None
        for lines in zip(*sources, strict=True):
            fills, twaps, statuses = map(json.loads, lines)
            h = fills["block_number"]
            if any(
                row["block_number"] != h or row["block_time"] != fills["block_time"]
                for row in (twaps, statuses)
            ):
                raise ValueError("sidecar feeds disagree")
            if previous is None:
                if start["height"] != h or start["coin"] != coin:
                    raise ValueError("opening mismatch")
            elif h != previous + 1:
                raise ValueError("sidecar gap")
            t = datetime.fromisoformat(fills["block_time"]).replace(tzinfo=UTC)
            row = {
                "height": h,
                "time": int(t.timestamp()) * 1000 + t.microsecond // 1000,
                "fills": [
                    {**item, "user": user}
                    for user, item in fills["events"]
                    if item["coin"] == coin
                ],
                "twap": twap_events(twaps, coin),
                "order_statuses": [
                    item for item in statuses["events"] if item["order"]["coin"] == coin
                ],
            }
            if previous is None:
                row["metadata"] = {
                    str(order["oid"]): order
                    for side in start["levels"]
                    for order in side
                }
            out.write(json.dumps(row, separators=(",", ":")) + "\n")
            previous = h
        if previous is None:
            raise ValueError("empty sidecar")


if __name__ == "__main__":
    start = json.loads(Path(sys.argv[1]).read_bytes())["data"]["Snapshot"]
    with open(sys.argv[5], "x") as f:
        convert(start["coin"], start, sys.argv[2:5], f)
