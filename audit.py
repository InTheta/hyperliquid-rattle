"""Stream a trusted replay without keeping its full output. Does not serve data."""

import hashlib
import json
import struct
import subprocess
import sys
from pathlib import Path


def consume(stream, source, window):
    header = struct.Struct("<4Q")
    row = struct.Struct("<6Q")
    batch = hashlib.sha256()
    segments = []
    prev = None
    total = [0, 0]
    states = 0
    changes = 0
    complete = False
    with source.open("rb") as f:
        while raw := f.read(48):
            op, _, height, *_ = row.unpack(raw)
            complete = op == 4
            if not complete:
                changes += int(op != 0)
                continue
            if prev is not None and height != prev + 1:
                raise ValueError("checkpoint gap")
            if states == 0:
                start = height
            frame = bytearray()
            for s in (0, 1):
                data = stream.read(32)
                h, side, n, m = header.unpack(data)
                if h != height or side != s or not m <= n <= 500000:
                    raise ValueError("invalid output header")
                frame += data
                block = stream.read((n + m) * 32)
                if len(block) != (n + m) * 32:
                    raise ValueError("truncated output")
                frame += block
                total[0] += n
                total[1] += m
            batch.update(frame)
            if height - start == window:
                segments.append(
                    {"start": start, "end": height, "digest": batch.hexdigest()}
                )
                start = height
                batch = hashlib.sha256(frame)
            states += 1
            prev = height
    if not complete or stream.read(1):
        raise ValueError("incomplete input or trailing output")
    if prev != start or not segments:
        segments.append({"start": start, "end": prev, "digest": batch.hexdigest()})
    return {
        "states": states,
        "changes": changes,
        "l4": total[0],
        "l2": total[1],
        "segments": segments,
    }


def audit(binary, source, window=5000):
    if window < 1 or not 0 < source.stat().st_size <= 512 << 20:
        raise ValueError("bad window or input size")
    with (
        source.open("rb") as inp,
        subprocess.Popen([binary.resolve()], stdin=inp, stdout=subprocess.PIPE) as p,
    ):
        try:
            summary = consume(p.stdout, source, window)
            if p.wait(timeout=20):
                raise RuntimeError("nonzero exit")
            return summary
        finally:
            if p.poll() is None:
                p.kill()


if __name__ == "__main__":
    print(json.dumps(audit(Path(sys.argv[1]), Path(sys.argv[2])), indent=2))
