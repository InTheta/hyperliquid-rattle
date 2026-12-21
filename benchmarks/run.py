"""Synthetic replay comparison. Requires only Python, rustc and a checked binary."""

import argparse
import hashlib
import os
import random
import statistics
import struct
import subprocess
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ROW = struct.Struct("<6Q")
LEVELS = 1024
BLOCKS = 128
EDITS = 128


def workload(seed):
    """Keep four orders per level. Never cancel an already consumed maker."""
    rng = random.Random(seed)
    initial = bytearray()
    queues = {}
    oid = 0
    for side in range(2):
        for index in range(LEVELS):
            price = (50000 + side + (2 * side - 1) * index) * 10**8
            queue = []
            for _ in range(4):
                oid += 1
                size = rng.randint(2, 100) * 100_000
                queue.append((oid, size))
                initial.extend(ROW.pack(0, side, oid, price, size, 0))
            queues[side, index] = price, queue
    initial.extend(ROW.pack(4, 0, 1, 0, 0, 0))
    full = bytearray(initial)
    sparse = bytearray(initial)
    for height in range(2, BLOCKS + 2):
        changes = bytearray()
        for _ in range(EDITS // 2):
            side = rng.randrange(2)
            # Concentrate activity near the spread while keeping deeper edits.
            index = int(LEVELS * rng.random() ** 3)
            price, queue = queues[side, index]
            pos = rng.randrange(4)
            old, size = queue[pos]
            new_size = rng.randint(2, 100) * 100_000
            action = rng.randrange(4)
            if action == 0:
                # Cross at the touch, consuming exactly one resting maker.
                price, queue = queues[side, 0]
                _, size = queue.pop(0)
                oid += 1
                changes.extend(ROW.pack(1, 1 - side, oid, price, size, 0))
            elif action == 1:
                changes.extend(ROW.pack(2, side, old, price, size // 2, size))
                changes.extend(ROW.pack(2, side, old, price, new_size, size // 2))
                queue[pos] = old, new_size
                continue
            else:
                queue.pop(pos)
                changes.extend(ROW.pack(3, side, old, price, 0, 0))
            oid += 1
            position = rng.randrange(3) if action == 2 else 3
            anchor = queue[position][0] if position < 3 else 0
            queue.insert(position, (oid, new_size))
            changes.extend(ROW.pack(1, side, oid, price, new_size, anchor))
        full.extend(changes)
        sparse.extend(changes)
        full.extend(ROW.pack(4, 0, height, 0, 0, 0))
    sparse.extend(ROW.pack(4, 0, 2, 0, 0, 0))
    return {"full": (full, BLOCKS + 1), "endpoints": (sparse, 2)}


def compile_control(folder):
    source = (ROOT / "book.rt").read_text()
    for annotation in (
        "#![dialect(Rust)]",
        "#[total]",
        "    ensures { result ≡ specs.fill maker taker }",
    ):
        if source.splitlines().count(annotation) != 1:
            raise RuntimeError("book.rt changed. Review the control transformation.")
        source = source.replace(annotation + "\n", "")
    path = folder / "control.rs"
    path.write_text(source)
    binary = folder / "control"
    subprocess.run(
        [
            "rustc",
            "--edition",
            "2021",
            "-C",
            "overflow-checks=yes",
            "-O",
            str(path),
            "-o",
            str(binary),
        ],
        check=True,
    )
    return binary


def benchmark(folder, binaries, mode, data, states, runs):
    source = folder / "input"
    source.write_bytes(data)
    print(
        f"\n{mode} ({states} states) input SHA-256 {hashlib.sha256(data).hexdigest()}"
    )
    outputs = []
    expected_size = states * 2 * (1 + LEVELS * 5) * 32
    with source.open("rb") as inp:
        for name, binary in binaries.items():
            target = folder / name
            inp.seek(0)
            with target.open("wb") as out:
                subprocess.run([binary], stdin=inp, stdout=out, check=True)
            if target.stat().st_size != expected_size:
                raise RuntimeError(f"{name} emitted an unexpected number of bytes")
            outputs.append(target)
        digest = hashlib.sha256()
        with outputs[0].open("rb") as a, outputs[1].open("rb") as b:
            while block := a.read(1024 * 1024):
                if block != b.read(len(block)):
                    raise RuntimeError(f"outputs differ in {mode}")
                digest.update(block)
        print(f"Matched {expected_size:,} bytes, SHA-256 {digest.hexdigest()}")
        times = {name: [] for name in binaries}
        with open(os.devnull, "wb") as sink:
            for i in range(runs):
                for name in reversed(binaries) if i % 2 else binaries:
                    inp.seek(0)
                    start = time.perf_counter_ns()
                    subprocess.run([binaries[name]], stdin=inp, stdout=sink, check=True)
                    times[name].append((time.perf_counter_ns() - start) / 1e6)
        for name, samples in times.items():
            print(
                f"{name}: median {statistics.median(samples):.3f} ms, min {min(samples):.3f}, max {max(samples):.3f}"
            )

        medians = {name: statistics.median(samples) for name, samples in times.items()}
        fastest, other = sorted(medians, key=medians.get)
        gap = 100 * (1 - medians[fastest] / medians[other])
        print(f"{mode} lower median: {fastest} used {gap:.1f}% less time than {other}")
        if gap < 5:
            print("Small gap. Repeat before drawing a conclusion.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--book", type=Path, help="Path to a trusted, checked executable"
    )
    parser.add_argument(
        "--runs", type=int, default=10, help="Even number of runs per binary and mode"
    )
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    if args.runs < 2 or args.runs % 2:
        parser.error("--runs must be even and at least 2")
    binary = args.book or os.getenv("BOOK")
    if not binary and "RATTLE_ROOT" in os.environ:
        binary = (
            Path(os.environ["RATTLE_ROOT"]) / "rattle/bazel-bin/hl_replay/hl_replay"
        )
    if not binary or not Path(binary).is_file():
        parser.error("Run ./demo.sh and set RATTLE_ROOT or pass --book")
    print(
        f"Seed {args.seed}, {LEVELS * 8:,} orders, {BLOCKS * EDITS:,} changes, {args.runs} runs per binary and mode"
    )
    subprocess.run(["rustc", "--version"], check=True)
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        binaries = {"rattle": Path(binary).resolve(), "rustc": compile_control(folder)}
        for name, path in binaries.items():
            print(f"{name} SHA-256 {hashlib.sha256(path.read_bytes()).hexdigest()}")
        for mode, (data, states) in workload(args.seed).items():
            benchmark(folder, binaries, mode, data, states, args.runs)


if __name__ == "__main__":
    main()
