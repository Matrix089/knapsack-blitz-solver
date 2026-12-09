# TEST_REPORT — 0/1 Knapsack exact solver (v2)

Local-only testing. No kit, no CLI, no upload, no submit, no signing,
no network. Python here is 3.12.3 (target is 3.13, code is stdlib-only
and version-neutral). Test file: `test_solver.py`, run as
`python3 test_solver.py`.

## Correctness (run twice, identical)

| check | result |
|---|---|
| 400 random small cases (N 0–18, W 0–60, weights/values incl. 0-weight and overweight items) vs brute-force enumeration | 400/400 match, both runs |
| 9 hand edge cases (empty, W=0 with zero-weight items, everything fits, zero-value items, identical items, dominance trap) | 9/9 pass, both runs |
| Cross-path: MITM / weight-DP / value-DP / Pareto on the same 60 instances | 60/60 agree, both runs |
| stdin end-to-end (3 cases incl. W=0 and N=0) | 22 / 0 / 0, both runs |

v1 bugs found by these tests and fixed in v2:
1. **Unsafe dominance pruning** — an item dominated by another can
   still belong to an optimal solution (counterexample A=(2,10),
   B=(3,9), C=(1,1), W=6, optimum 20 uses both A and B). Pruning
   removed. The dominance-trap case is now a hand test.
2. **W=0 early return** dropped zero-weight positive-value items.
   Fixed: preprocessing runs before any capacity check.

## Benchmarks (run twice; answers identical, times ±5%)

| group | n | W | answer | run 1 | run 2 | path used |
|---|---|---|---|---|---|---|
| small-N MITM | 34 | 10^12 | 20010284 | 0.000s | 0.000s | MITM (total weight fits, early exit) |
| N=100 W=10000 | 100 | 10000 | 5404 | 0.053s | 0.049s | weight/value DP |
| N=1000 W=100000 | 1000 | 100000 | 35121 | 5.17s | 5.07s | value DP |
| large-W sparse | 200 | 10^9 | 100878618 | 0.000s | 0.000s | early exit (total weight fits) |
| large-value | 300 | 50000 | 103498276 | 1.41s | 1.38s | weight DP |
| N=2000 W=500 | 2000 | 500 | 5446 | 0.069s | 0.066s | weight DP |
| frontier-heavy (w=v=1..500) | 500 | 50000 | 50000 | 1.95s | 1.88s | weight DP |

v1 → v2 speedups on the two slow groups: N=1000/W=100000
14.63s → 5.1s; frontier-heavy 12.56s → 1.9s (cost-model path
selection; see `solve_one`).

## Known limitations

- Pure-Python O(N·W) / O(N·Σv) DP is the bottleneck: the worst
  measured group (N=1000, W=100000, values 1–100) still takes ~5s.
  If hidden cases are much larger in both N and W (or Σv), runtime
  grows linearly in that product; no stdlib-only trick removes it
  (no numpy, no multiprocessing — CPU time is what is graded).
- Pareto DP can explode when the nondominated frontier is huge
  (tens of thousands of states); the cost model avoids it in that
  regime, but a case engineered to make all three estimates large
  (large N, large W, large Σv, dense frontier) has no fast path.
- No branch-and-bound: on adversarial structured data (e.g. strongly
  correlated weights/values with huge W and Σv) a good B&B could beat
  DP; not implemented.
- Input is assumed well-formed (T then N/W pairs). Malformed input
  stops at the first missing number rather than erroring.
