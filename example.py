"""Generate a tiny, entirely synthetic two-sided book with associated events."""

import json
import struct
import sys
from pathlib import Path

from replay import replay


def create(binary, directory):
    directory.mkdir(mode=0o700)
    rows = [
        (0, 0, 1, 9900000000, 100000000, 0),
        (0, 0, 2, 9900000000, 200000000, 0),
        (0, 1, 3, 10000000000, 300000000, 0),
        (4, 0, 10, 0, 0, 0),
        (1, 0, 4, 9900000000, 50000000, 2),
        (2, 1, 3, 10000000000, 250000000, 300000000),
        (4, 0, 11, 0, 0, 0),
        (3, 0, 4, 9900000000, 0, 0),
        (4, 0, 12, 0, 0, 0),
    ]
    wire = directory / "input"
    wire.write_bytes(b"".join(struct.pack("<6Q", *r) for r in rows))
    result = directory / "output"
    replay(binary, wire, result)
    common = {
        "coin": "DEMO",
        "tid": 7,
        "time": 11000,
        "px": "100",
        "sz": "0.5",
        "hash": "example",
    }
    events = [
        {"height": 10, "time": 10000},
        {
            "height": 11,
            "time": 11000,
            "fills": [
                {**common, "user": "seller", "side": "A", "crossed": False},
                {**common, "user": "buyer", "side": "B", "crossed": True},
            ],
            "twap": [{"user": "buyer", "data": {"status": "active"}}],
        },
        {"height": 12, "time": 12000},
    ]
    side = directory / "events"
    side.write_text("".join(json.dumps(event) + "\n" for event in events))
    config = {
        "DEMO": {
            "input": str(wire.resolve()),
            "output": str(result.resolve()),
            "events": str(side.resolve()),
        }
    }
    (directory / "manifest.json").write_text(json.dumps(config))
    return config


if __name__ == "__main__":
    create(Path(sys.argv[1]), Path(sys.argv[2]))
