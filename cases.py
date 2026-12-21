"""Small deterministic fixtures complement the historical replay."""

import resource
import struct
import subprocess
import sys
from pathlib import Path

resource.setrlimit(resource.RLIMIT_CORE, (0, 0))


def run(rows, valid):
    result = subprocess.run(
        [str(Path(sys.argv[1]).resolve())],
        input=b"".join(struct.pack("<6Q", *r) for r in rows),
        check=False,
        capture_output=True,
        timeout=10,
    )
    assert (result.returncode == 0) == valid, (
        rows,
        result.returncode,
        result.stderr[:300],
    )
    if not valid:
        # Panic can leave a partial binary frame. Never consume failed output.
        assert b"panicked at" in result.stderr, result.stderr[:300]
        return []
    return list(struct.iter_unpack("<4Q", result.stdout))


seed = [
    (0, 0, 1, 90, 7, 0),
    (0, 1, 2, 100, 5, 0),
    (0, 1, 3, 100, 6, 0),
    (4, 0, 10, 0, 0, 0),
]
expected = [
    (10, 0, 1, 1),
    (0, 1, 90, 7),
    (0, 90, 7, 1),
    (10, 1, 2, 1),
    (1, 2, 100, 5),
    (1, 3, 100, 6),
    (1, 100, 11, 2),
]
finish = (4, 0, 11, 0, 0, 0)
assert run(seed, True) == expected
assert run(seed + [(1, 1, 4, 100, 2, 3), finish], True)[-4:] == [
    (1, 2, 100, 5),
    (1, 4, 100, 2),
    (1, 3, 100, 6),
    (1, 100, 13, 3),
]
assert run(seed + [(1, 0, 4, 100, 8, 0), finish], True)[-3:] == [
    (11, 1, 1, 1),
    (1, 3, 100, 3),
    (1, 100, 3, 1),
]
assert run(seed + [(2, 1, 2, 100, 3, 5), (3, 1, 3, 100, 0, 0), finish], True)[-2:] == [
    (1, 2, 100, 3),
    (1, 100, 3, 1),
]
bad = [
    (1, 1, 4, 100, 2, 999),
    (1, 1, 4, 101, 2, 3),
    (1, 0, 4, 100, 2, 3),
    (1, 1, 2, 100, 2, 0),
    (2, 1, 2, 100, 1, 7),
    (3, 1, 5, 100, 0, 0),
    (4, 0, 12, 0, 0, 0),
    (4, 0, 10, 0, 0, 0),
    (1, 1, 4, 100, 2**64 - 1, 0),
]
for event in bad:
    run(seed + [event, finish], False)
run([seed[0], seed[0], seed[-1]], False)
run([seed[0], (0, 1, 4, 90, 1, 0), seed[-1]], False)
run([seed[0], (0, 0, 5, 91, 1, 0), seed[-1]], False)
run(seed + [(3, 0, 1, 90, 0, 0)], False)
assert (
    run(seed + [(3, 0, 1, 90, 0, 0), (1, 0, 1, 90, 7, 0), finish], True)[-7:][1:3]
    == expected[1:3]
)
# Reuse the same buffer across shrinking sides, an empty book and regrowth.
# Compare the entire stream so stale tail bytes cannot go unnoticed.
clear = [(3, s, oid, px, 0, 0) for _, s, oid, px, _, _ in seed[:-1]]
regrow = [(1, 0, 10 + i, 95 - i, 1, 0) for i in range(6)]
assert run(seed + clear + [finish] + regrow + [(4, 0, 12, 0, 0, 0)], True) == (
    expected
    + [(11, 0, 0, 0), (11, 1, 0, 0), (12, 0, 6, 6)]
    + [(0, 10 + i, 95 - i, 1) for i in range(6)]
    + [(0, 95 - i, 1, 1) for i in range(6)]
    + [(12, 1, 0, 0)]
)
print("6 positive and 13 rejection cases passed")
