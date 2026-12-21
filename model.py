"""Deterministic synthetic differential test using a price-to-FIFO model."""

import random
import struct
import subprocess
import sys
from collections import Counter


def check(binary, seed):
    rng = random.Random(seed)
    bids, asks = {}, {}
    qty = {}
    wire = bytearray()
    expected = bytearray()
    counts = Counter()

    def emit(op, s, oid, p=0, q=0, aux=0):
        wire.extend(struct.pack("<6Q", op, s, oid, p, q, aux))

    def row(*values):
        expected.extend(struct.pack("<4Q", *values))

    for h in range(1, 101):
        for n in range(10 if h > 1 else 0):
            s = rng.randrange(2)
            own, other = (asks, bids) if s else (bids, asks)
            action = rng.choice(["add", "add", "add", "resize", "remove"])
            if own and action != "add":
                p = rng.choice(list(own))
                queue = own[p]
                oid = rng.choice(queue)
                counts[action] += 1
                if action == "resize":
                    q = rng.randrange(1, 101)
                    emit(2, s, oid, p, q, qty[oid])
                    qty[oid] = q
                else:
                    emit(3, s, oid, p)
                    queue.remove(oid)
                    del qty[oid]
                    if not queue:
                        del own[p]
                continue
            oid = h * 10 + n
            p = rng.randrange(95, 106)
            q = rng.randrange(1, 101)
            anchor = rng.choice(own[p]) if p in own and rng.randrange(2) else 0
            counts["anchor" if anchor else "add"] += 1
            emit(1, s, oid, p, q, anchor)
            for px in sorted(other, reverse=bool(s)):
                if not q or (px < p if s else px > p):
                    break
                queue = other[px]
                while queue and q:
                    maker = queue[0]
                    take = min(q, qty[maker])
                    counts["matches"] += 1
                    qty[maker] -= take
                    q -= take
                    if not qty[maker]:
                        queue.pop(0)
                        del qty[maker]
                if not queue:
                    del other[px]
            if q:
                queue = own.setdefault(p, [])
                queue.insert(queue.index(anchor) if anchor else len(queue), oid)
                qty[oid] = q
        emit(4, 0, h)
        for s, side in enumerate((bids, asks)):
            prices = sorted(side, reverse=not s)
            row(h, s, sum(map(len, side.values())), len(side))
            for p in prices:
                for oid in side[p]:
                    row(s, oid, p, qty[oid])
            for p in prices:
                row(s, p, sum(qty[o] for o in side[p]), len(side[p]))
    actual = subprocess.run(
        [binary], input=wire, stdout=subprocess.PIPE, timeout=30, check=True
    ).stdout
    if actual != expected:
        raise ValueError(f"Seed {seed} differs from the queue model")
    return counts


if __name__ == "__main__":
    total = Counter()
    for seed in range(10):
        total.update(check(sys.argv[1], seed))
    print("10 seeds, 1000 states matched", dict(total))
