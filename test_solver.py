#!/usr/bin/env python3
"""Local tests for main.py: brute-force correctness + benchmarks.

Usage: python3 test_solver.py [--quick]
No network, stdlib only.
"""
import itertools
import random
import subprocess
import sys
import time

sys.path.insert(0, ".")
from main import solve_one  # noqa: E402


def brute(items, W):
    best = 0
    n = len(items)
    for mask in range(1 << n):
        w = v = 0
        for i in range(n):
            if mask >> i & 1:
                w += items[i][0]
                v += items[i][1]
        if w <= W and v > best:
            best = v
    return best


def test_correctness(seed=0, cases=400):
    rnd = random.Random(seed)
    checked = 0
    for _ in range(cases):
        n = rnd.randint(0, 18)
        W = rnd.randint(0, 60)
        items = [(rnd.randint(0, 25), rnd.randint(0, 30)) for _ in range(n)]
        # sprinkle edge shapes
        if rnd.random() < 0.3 and items:
            i = rnd.randrange(len(items))
            items[i] = (0, rnd.randint(1, 20))          # zero weight
        if rnd.random() < 0.3 and items:
            i = rnd.randrange(len(items))
            items[i] = (rnd.randint(61, 120), rnd.randint(1, 20))  # overweight
        got = solve_one(list(items), W)
        want = brute(items, W)
        if got != want:
            print(f"MISMATCH W={W} items={items} got={got} want={want}")
            return False
        checked += 1
    print(f"correctness: {checked}/{cases} random small cases match brute force")
    return True


def test_edges():
    cases = [
        ([], 10, 0),
        ([(5, 10)], 0, 0),
        ([(0, 7), (0, 3), (5, 10)], 5, 20),
        ([(10, 5), (20, 9)], 5, 0),
        ([(3, 4), (4, 5), (5, 6)], 100, 15),   # everything fits
        ([(2, 3), (2, 3), (2, 3)], 4, 6),
        ([(1, 0), (2, 5)], 2, 5),              # zero value item
        ([(1, 5), (1, 5), (1, 5)], 2, 10),
        # dominance trap: A=(2,10) dominates B=(3,9), yet the
        # optimum A+B+C=20 contains both A and B.
        ([(2, 10), (3, 9), (1, 1)], 6, 20),
    ]
    for items, W, want in cases:
        got = solve_one(list(items), W)
        assert got == want, f"edge {items} W={W}: got {got} want {want}"
    print(f"edges: {len(cases)}/{len(cases)} hand cases pass")


def bench(name, items, W, expect=None):
    t0 = time.perf_counter()
    got = solve_one(list(items), W)
    dt = time.perf_counter() - t0
    ok = "" if expect is None else ("OK" if got == expect else f"WRONG want={expect}")
    print(f"bench {name}: n={len(items)} W={W} -> {got}  {dt:.3f}s {ok}")
    return dt, got


def run_benchmarks(seed=1):
    rnd = random.Random(seed)
    # 1. small N (MITM path)
    items = [(rnd.randint(1, 10**9), rnd.randint(1, 10**6)) for _ in range(34)]
    bench("small-N MITM", items, 10**12)
    # 2. N=100, W=10000 (weight DP path)
    items = [(rnd.randint(1, 200), rnd.randint(1, 100)) for _ in range(100)]
    bench("N=100 W=10000", items, 10000)
    # 3. N=1000, W=100000 (weight DP at the cap)
    items = [(rnd.randint(1, 500), rnd.randint(1, 100)) for _ in range(1000)]
    bench("N=1000 W=100000", items, 100000)
    # 4. large capacity, sparse (Pareto path)
    items = [(rnd.randint(1, 10**6), rnd.randint(1, 10**6)) for _ in range(200)]
    bench("large-W sparse", items, 10**9)
    # 5. large values, moderate W (value DP would be bad; Pareto/weight path)
    items = [(rnd.randint(1, 1000), rnd.randint(10**5, 10**6)) for _ in range(300)]
    bench("large-value", items, 50000)
    # 6. many items, tiny W
    items = [(rnd.randint(1, 50), rnd.randint(1, 50)) for _ in range(2000)]
    bench("N=2000 W=500", items, 500)
    # 7. worst-ish for Pareto: weights 1..n, values ~ weights (frontier ~ W)
    items = [(i, i) for i in range(1, 501)]
    bench("frontier-heavy", items, 50000)


def test_cross_paths(seed=7, cases=60):
    """All four algorithm paths must agree on the same instances."""
    from main import _mitm, _dp_weight, _dp_value, _dp_pareto, _preprocess
    rnd = random.Random(seed)
    checked = 0
    for _ in range(cases):
        n = rnd.randint(5, 30)
        W = rnd.randint(20, 300)
        items = [(rnd.randint(1, 60), rnd.randint(1, 60)) for _ in range(n)]
        _, kept = _preprocess(list(items), W)
        if not kept:
            continue
        vals = {
            "mitm": _mitm(kept, W),
            "weight": _dp_weight(kept, W),
            "value": _dp_value(kept, W),
            "pareto": _dp_pareto(kept, W),
        }
        assert len(set(vals.values())) == 1, f"path disagreement {vals} items={items} W={W}"
        checked += 1
    print(f"cross-path: {checked}/{cases} instances, MITM/weight/value/Pareto all agree")


def test_stdin():
    inp = b"3\n3 5\n1 6\n2 10\n3 12\n1 0\n5 7\n0 10\n"
    p = subprocess.run([sys.executable, "main.py"], input=inp,
                       capture_output=True)
    out = p.stdout.decode().strip().splitlines()
    assert out == ["22", "0", "0"], f"stdin test: {out} rc={p.returncode} err={p.stderr!r}"
    print("stdin: 3 cases -> 22/0/0 pass")


if __name__ == "__main__":
    ok = test_correctness()
    test_edges()
    test_cross_paths()
    test_stdin()
    run_benchmarks()
    print("ALL PASS" if ok else "FAILURES PRESENT")
