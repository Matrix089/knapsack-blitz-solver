#!/usr/bin/env python3
"""0/1 knapsack exact solver (v2).

Reads from stdin:
    T
    per case: N W, then N lines of "weight value"
Writes one line per case: maximum total value within capacity W.
Exact optimal value only; standard library only; no network.

Algorithm selection per case (after preprocessing):
  * N <= 40           -> meet-in-the-middle
  * sum(values) small -> DP over total value (comprehension inner loop)
  * W small enough    -> DP over capacity (comprehension inner loop)
  * otherwise         -> sparse Pareto-frontier DP

v2 changes vs v1:
  * REMOVED the unsafe dominance pruning (see _preprocess note).
    A dominated item can still belong to an optimal solution.
  * value-DP inner loop rewritten with list comprehensions.
  * Pareto merge cleaned up (was duplicated lines).
  * wider value-DP window now that it is fast.
"""

import sys
from bisect import bisect_right


def _preprocess(items, W):
    """Return (base_value, items) after trivial reductions.

    - zero-weight positive-value items are always taken;
    - zero-weight zero/negative-value items are dropped;
    - items heavier than W can never be taken;
    - negative-value items are never useful.
    """
    base = 0
    kept = []
    for w, v in items:
        if v <= 0:
            continue
        if w <= 0:
            base += v
            continue
        if w > W:
            continue
        kept.append((w, v))
    # NOTE (v1 bug, fixed in v2): dominance pruning is NOT safe for
    # 0/1 knapsack. If A dominates B (w_A <= w_B, v_A >= v_B), an
    # optimal solution can still contain both: e.g. A=(2,10),
    # B=(3,9), C=(1,1), W=6 has optimum A+B+C=20. Dropping B
    # would lose it. So no dominance pruning at all.
    return base, kept


def _mitm(items, W):
    """Meet-in-the-middle, exact. Good for N up to ~40."""
    n = len(items)
    half = n // 2
    left, right = items[:half], items[half:]

    def subsets(part):
        out = [(0, 0)]
        for w, v in part:
            out += [(sw + w, sv + v) for sw, sv in out
                    if sw + w <= W]
        return out

    def pareto(pairs):
        pairs.sort()
        res = []
        best = -1
        for w, v in pairs:
            if v > best:
                res.append((w, v))
                best = v
        return res

    L = pareto(subsets(left))
    R = pareto(subsets(right))
    rw = [w for w, _ in R]
    rv = [v for _, v in R]
    best = 0
    for w, v in L:
        if w > W:
            continue
        j = bisect_right(rw, W - w) - 1
        if j >= 0:
            cand = v + rv[j]
            if cand > best:
                best = cand
    return best


def _dp_weight(items, W):
    """Classic DP over capacity. dp[w] = best value with weight <= w."""
    dp = [0] * (W + 1)
    for wi, vi in items:
        # dp[w] = max(dp[w], dp[w-wi] + vi) for w >= wi.
        # List comprehension keeps the inner loop fast.
        prev = dp[:-wi]
        new = [a + vi if a + vi > b else b
               for a, b in zip(prev, dp[wi:])]
        dp[wi:] = new
    return dp[W]


def _dp_value(items, W):
    """DP over total value. best[v] = min weight achieving value v.

    Inner loop as list comprehensions (C-speed per element) instead
    of a Python-level descending loop.
    """
    total = sum(v for _, v in items)
    INF = W + 1
    best = [INF] * (total + 1)
    best[0] = 0
    for wi, vi in items:
        cand = [x + wi if x < INF else INF for x in best[:total + 1 - vi]]
        best[vi:] = [a if a < b else b for a, b in zip(best[vi:], cand)]
    for v in range(total, -1, -1):
        if best[v] <= W:
            return v
    return 0


def _dp_pareto(items, W):
    """Sparse Pareto-frontier DP.

    Maintains the nondominated (weight, value) frontier, sorted by
    weight with strictly increasing values. Merging a new item and
    pruning dominated states keeps the frontier small on most data.
    """
    frontier = [(0, 0)]
    for wi, vi in items:
        new = [(w + wi, v + vi) for w, v in frontier
               if w + wi <= W]
        # merge the two weight-sorted lists, then prune dominated
        # states (same weight -> keep max value; higher weight must
        # beat all lighter states' values to survive)
        a, b = frontier, new
        i = j = 0
        merged = []
        while i < len(a) or j < len(b):
            if j >= len(b) or (i < len(a) and a[i][0] <= b[j][0]):
                merged.append(a[i])
                i += 1
            else:
                merged.append(b[j])
                j += 1
        pruned = []
        best = -1
        for w, v in merged:
            if v > best:
                pruned.append((w, v))
                best = v
        frontier = pruned
    return frontier[-1][1] if frontier else 0


def solve_one(items, W):
    if not items:
        return 0
    # NB: do NOT early-return on W <= 0 here: zero-weight items
    # with positive value are still takeable (v1 bug: they were
    # dropped when W == 0).
    base, items = _preprocess(items, W)
    if not items:
        return base
    total_w = sum(w for w, _ in items)
    if total_w <= W:
        return base + sum(v for _, v in items)
    n = len(items)
    total_v = sum(v for _, v in items)
    if n <= 40:
        return base + _mitm(items, W)
    # Cost model (calibrated on this machine, CPython 3.12):
    #   weight/value DP inner loops are list comprehensions,
    #   ~7M element-ops/s; Pareto merge does tuple work,
    #   ~1M states/s. Pick the cheapest estimate. (A probe that
    #   timed Pareto on a 50k-state frontier confirmed Pareto can
    #   be far slower than its op count suggests when the frontier
    #   is large, hence the 7x penalty.)
    t_weight = n * W / 7_000_000
    t_value = n * total_v / 7_000_000
    t_pareto = n * min(W, total_v) / 1_000_000
    best = min(t_weight, t_value, t_pareto)
    if best == t_value:
        return base + _dp_value(items, W)
    if best == t_weight:
        return base + _dp_weight(items, W)
    return base + _dp_pareto(items, W)


def solve() -> None:
    data = list(map(int, sys.stdin.buffer.read().split()))
    if not data:
        return
    t = data[0]
    idx = 1
    out = []
    for _ in range(t):
        if idx + 1 >= len(data):
            break
        n = data[idx]
        W = data[idx + 1]
        idx += 2
        items = []
        for _ in range(n):
            if idx + 1 >= len(data):
                break
            items.append((data[idx], data[idx + 1]))
            idx += 2
        out.append(str(solve_one(items, W)))
    sys.stdout.write("\n".join(out))
    if out:
        sys.stdout.write("\n")


if __name__ == "__main__":
    solve()
