"""Publish a complete, validated historical output or leave the destination absent."""

import argparse
import os
import resource
import struct
import subprocess
import tempfile
from pathlib import Path

from views import frames


def limits():
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_FSIZE, (8 << 30, 8 << 30))
    resource.setrlimit(resource.RLIMIT_AS, (4 << 30, 4 << 30))


def replay(binary, source, dest):
    if dest.exists():
        raise FileExistsError(dest)
    if not 0 < source.stat().st_size <= 64 << 20:
        raise ValueError("segment must be 1 byte to 64 MiB")
    with (
        source.open("rb") as inp,
        tempfile.TemporaryDirectory(dir=dest.parent) as folder,
    ):
        scratch = Path(folder) / "output"
        with scratch.open("xb") as out:
            subprocess.run(
                [str(binary.resolve())],
                stdin=inp,
                stdout=out,
                check=True,
                timeout=180,
                preexec_fn=limits,
            )
            out.flush()
            os.fsync(out.fileno())
        inp.seek(0)

        def checkpoints():
            while raw := inp.read(48):
                op, _, h, *_ = struct.unpack("<6Q", raw)
                if op == 4:
                    yield h

        count = 0
        with scratch.open("rb") as f:
            for h, frame in zip(checkpoints(), frames(f), strict=True):
                if h != frame.height:
                    raise ValueError("unexpected checkpoint")
                count += 1
        if not count:
            raise ValueError("empty output")
        os.link(scratch, dest)
        return count


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for field in ["binary", "source", "destination"]:
        parser.add_argument(field, type=Path)
    args = parser.parse_args()
    print("Validated checkpoints", replay(args.binary, args.source, args.destination))
