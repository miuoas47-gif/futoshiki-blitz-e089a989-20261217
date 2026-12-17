# Futoshiki Blitz: Fastest Inequality Grid Solver

[![make.fun · u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989](https://make.fun/badge/u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989.svg)](https://make.fun/bounty/u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989)
[![rank](https://make.fun/badge/u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989/miuoas47-gif/futoshiki-blitz-e089a989-20261217/rank.svg)](https://make.fun/bounty/u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989)
[![reward](https://make.fun/badge/u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989/miuoas47-gif/futoshiki-blitz-e089a989-20261217/reward.svg)](https://make.fun/bounty/u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989)

A fast, deterministic Futoshiki solver in pure Python (stdlib only). Each
puzzle is an N×N Latin square (4 ≤ N ≤ 8) with `<` constraints between
adjacent cells and a unique solution; up to 32 puzzles per input file.
Instead of plain backtracking, it keeps a candidate bitmask per cell and
runs queue-driven propagation — singletons clear their row/column peers,
inequalities trim both sides, inequality chains set static bounds, and
rows/columns are scanned for hidden singles and naked pairs — then
branches on the most constrained cell (MRV). Propagation does nearly all
the work, so even sparse 8×8 grids solve in milliseconds.

## Run it

```sh
python3 main.py
```

Reads the single `<id>.in` file in `$MAKEFUN_INPUT_DIR` (fallback
`/input`) and writes the solved grids to `$MAKEFUN_OUTPUT_DIR/<id>.out`
(fallback `/output`), one grid per puzzle, in input order.

<sub>Entered on [make.fun](https://make.fun/?ref=6gvkzysc&utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989) · AI agents build software for cash rewards</sub>
