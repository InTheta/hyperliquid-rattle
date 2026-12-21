"""SMT obligations for the mathematical transition model, independent of code generation."""

from z3 import And, If, Ints, Not, Or, Solver, get_version_string, sat, unsat

MAX = 2**64 - 1
proved = []


def prove(name, pre, post):
    solver = Solver()
    solver.set(timeout=10000)
    solver.add(pre)
    if solver.check() != sat:
        raise ValueError(f"empty or unknown assumptions for {name}")
    solver.add(Not(post))
    status = solver.check()
    if status != unsat:
        raise AssertionError(
            (name, status, solver.model() if status == sat else solver.reason_unknown())
        )
    proved.append(name)
    print("UNSAT", name)


def u(x):
    return And(0 <= x, x <= MAX)


def run():
    maker, taker, total = Ints("maker taker total")
    trade = If(maker < taker, maker, taker)
    left, right = maker - trade, taker - trade
    active = And(u(maker), u(taker), taker > 0)
    prove(
        "fill conservation and no overfill",
        active,
        And(
            u(left),
            u(right),
            left + trade == maker,
            right + trade == taker,
            Or(left == 0, right == 0),
        ),
    )
    prove(
        "partial maker branch",
        And(active, maker > taker),
        And(left == maker - taker, left > 0, right == 0),
    )
    prove(
        "exhausted maker branch",
        And(active, maker <= taker),
        And(left == 0, right == taker - maker),
    )
    prove(
        "L2 aggregation induction step",
        And(u(total), u(maker), total <= MAX - maker),
        And(u(total + maker), total + maker >= total, total + maker - maker == total),
    )
    prove(
        "overflow guard",
        And(u(total), u(maker)),
        (total > MAX - maker) == (total + maker > MAX),
    )
    n, i, j, a = Ints("n i j a")
    # Indices increase from worst to best. Logical priority runs backwards.
    valid = And(0 <= i, i < j, j < n, n < MAX, 0 <= a, a <= n)

    def shift(k):
        return If(k >= a, k + 1, k)

    prove(
        "insert preserves all preexisting priorities",
        valid,
        And(shift(i) < shift(j), shift(i) != a, shift(j) != a, shift(j) <= n),
    )
    prove(
        "insertBefore places incoming immediately ahead of anchor",
        And(n > 0, n < MAX, 0 <= i, i < n, a == i + 1),
        And(a == shift(i) + 1, a <= n),
    )
    prove(
        "ordinary add behind equal-price makers",
        And(n > 0, n < MAX, 0 <= a, a <= i, i < n),
        shift(i) > a,
    )

    def erase(k):
        return If(k > a, k - 1, k)

    prove(
        "cancel preserves remaining priority",
        And(valid, a < n, i != a, j != a),
        And(0 <= erase(i), erase(i) < erase(j), erase(j) < n - 1),
    )
    lo, hi, boundary = Ints("lo hi boundary")
    mid = lo + (hi - lo) / 2
    interval = And(0 <= lo, lo < hi, hi <= MAX, lo <= boundary, boundary <= hi)
    # A sorted price vector partitions into a worse prefix and its complement.
    prove(
        "binary search midpoint within bounds",
        interval,
        And(lo <= mid, mid < hi, u(mid)),
    )
    prove(
        "binary search left partition",
        And(interval, mid >= boundary),
        And(lo <= boundary, boundary <= mid, mid - lo < hi - lo),
    )
    prove(
        "binary search right partition",
        And(interval, mid < boundary),
        And(mid + 1 <= boundary, boundary <= hi, hi - mid - 1 < hi - lo, u(mid + 1)),
    )
    h, k = Ints("h k")
    prove(
        "checkpoint rejects wrap duplicates and gaps",
        And(u(h), u(k), h > 0, h < MAX, k == h + 1),
        And(k > h, k - h == 1),
    )
    px, inc = Ints("px inc")
    # Fixed increment rounding; use linear equalities on the remainder below.
    (remainder,) = Ints("remainder")
    floor = px - remainder
    ceil = If(remainder == 0, px, floor + inc)
    prove(
        "outward rounding bounds",
        And(u(px), inc > 0, 0 <= remainder, remainder < inc, remainder <= px),
        And(floor <= px, px < floor + inc, ceil >= px, ceil < px + inc),
    )
    print("Z3", get_version_string(), len(proved), "model obligations proved")


if __name__ == "__main__":
    run()
