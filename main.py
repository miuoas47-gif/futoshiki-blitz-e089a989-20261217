#!/usr/bin/env python3
"""Futoshiki Blitz: fastest inequality grid solver.

Each puzzle is an N x N Latin square (values 1..N once per row and
column) with extra ``<`` constraints between side-adjacent cells and a
unique solution.  The solver keeps a candidate bitmask per cell and
combines queue-driven constraint propagation with MRV branching:

* a singleton cell removes its value from every row/column peer;
* an inequality ``a < b`` trims ``a`` to values below ``max(b)`` and
  ``b`` to values above ``min(a)`` whenever either side shrinks, and
  inequality chains give each cell a static lower/upper bound
  (``a < b < c`` forces ``c >= 3``) before search even starts;
* each row/column is also scanned for hidden singles (a value that
  fits in only one cell of the unit) and naked pairs (two cells
  holding the same two candidates, which no other cell in the unit
  may then take) -- both detected with a few bitwise operations;
* branching picks the undecided cell with the fewest candidates
  (minimum remaining values, ties broken by inequality degree) and
  tries its values in increasing order, copying the small mask list
  for each branch.

Propagation does almost all of the work on well-posed puzzles, so the
search tree stays tiny even for sparse 8x8 grids.  Everything is
deterministic: identical input always yields identical output.
"""

import os
import sys

sys.setrecursionlimit(10000)


class Puzzle:
    """Precomputed structure for one grid size / inequality layout."""

    __slots__ = (
        "n", "cells", "full", "peers", "less_than", "greater_than",
        "units", "degree", "bounds",
    )

    def __init__(self, n, inequalities):
        self.n = n
        self.cells = n * n
        self.full = (1 << n) - 1
        peers = []
        for r in range(n):
            for c in range(n):
                ps = [r * n + cc for cc in range(n) if cc != c]
                ps += [rr * n + c for rr in range(n) if rr != r]
                peers.append(tuple(ps))
        self.peers = peers
        self.units = [tuple(r * n + c for c in range(n)) for r in range(n)]
        self.units += [tuple(r * n + c for r in range(n)) for c in range(n)]
        # less_than[x]: cells y with x < y ; greater_than[x]: cells y
        # with y < x.  When x shrinks, each such neighbour may trim.
        less_than = [[] for _ in range(self.cells)]
        greater_than = [[] for _ in range(self.cells)]
        for a, b in inequalities:
            less_than[a].append(b)
            greater_than[b].append(a)
        self.less_than = [tuple(v) for v in less_than]
        self.greater_than = [tuple(v) for v in greater_than]
        self.degree = [
            len(less_than[i]) + len(greater_than[i])
            for i in range(self.cells)
        ]
        # Static bounds from inequality chains: relax lower/upper
        # value indices along every a < b edge until stable (the
        # graph is acyclic in any solvable puzzle, so this ends).
        low = [0] * self.cells
        high = [n - 1] * self.cells
        changed = True
        while changed:
            changed = False
            for a, b in inequalities:
                if low[b] < low[a] + 1:
                    low[b] = low[a] + 1
                    changed = True
                if high[a] > high[b] - 1:
                    high[a] = high[b] - 1
                    changed = True
        self.bounds = [
            ((1 << (high[i] + 1)) - 1) & ~((1 << low[i]) - 1)
            for i in range(self.cells)
        ]


def _drain(puz, masks, stack):
    """Process the shrink queue: singletons and inequality trims."""
    peers = puz.peers
    less_than = puz.less_than
    greater_than = puz.greater_than
    in_stack = bytearray(puz.cells)
    for cell in stack:
        in_stack[cell] = 1
    while stack:
        cell = stack.pop()
        in_stack[cell] = 0
        mask = masks[cell]
        if mask == 0:
            return False
        if mask & (mask - 1) == 0:
            # Singleton: no peer may take this value.
            for peer in peers[cell]:
                pm = masks[peer]
                if pm & mask:
                    pm &= ~mask
                    if pm == 0:
                        return False
                    masks[peer] = pm
                    if not in_stack[peer]:
                        in_stack[peer] = 1
                        stack.append(peer)
        # cell < other  =>  other > min(cell)
        low = (mask & -mask).bit_length() - 1  # index of smallest value
        if low:
            keep = ~((1 << (low + 1)) - 1)
            for other in less_than[cell]:
                om = masks[other]
                trimmed = om & keep
                if trimmed != om:
                    if trimmed == 0:
                        return False
                    masks[other] = trimmed
                    if not in_stack[other]:
                        in_stack[other] = 1
                        stack.append(other)
        # other < cell  =>  other < max(cell)
        high = mask.bit_length() - 1  # index of largest value
        if high < puz.n - 1:
            keep = (1 << high) - 1
            for other in greater_than[cell]:
                om = masks[other]
                trimmed = om & keep
                if trimmed != om:
                    if trimmed == 0:
                        return False
                    masks[other] = trimmed
                    if not in_stack[other]:
                        in_stack[other] = 1
                        stack.append(other)
    return True


def _scan_units(puz, masks, stack):
    """Hidden singles and naked pairs per row/column.

    Returns 1 if any mask shrank (changed cells pushed on ``stack``),
    0 at a fixpoint, -1 on contradiction.
    """
    changed = False
    full = puz.full
    for unit in puz.units:
        seen_once = 0
        seen_twice = 0
        pair_counts = {}
        for cell in unit:
            mask = masks[cell]
            seen_twice |= seen_once & mask
            seen_once |= mask
            if mask.bit_count() == 2:
                pair_counts[mask] = pair_counts.get(mask, 0) + 1
        if seen_once != full:
            return -1  # some value fits nowhere in this unit
        hidden = seen_once & ~seen_twice
        while hidden:
            bit = hidden & -hidden
            hidden ^= bit
            for cell in unit:
                if masks[cell] & bit:
                    if masks[cell] != bit:
                        masks[cell] = bit
                        stack.append(cell)
                        changed = True
                    break
            else:
                return -1
        for pair, count in pair_counts.items():
            if count != 2:
                continue
            for cell in unit:
                mask = masks[cell]
                if mask != pair and mask & pair:
                    mask &= ~pair
                    if mask == 0:
                        return -1
                    masks[cell] = mask
                    stack.append(cell)
                    changed = True
    return 1 if changed else 0


def propagate(puz, masks, stack):
    """Shrink ``masks`` in place to a fixpoint; False on contradiction.

    ``stack`` holds cells whose masks just shrank (initially: every
    given / branched cell, or all cells for a fresh puzzle).
    """
    while True:
        if not _drain(puz, masks, stack):
            return False
        result = _scan_units(puz, masks, stack)
        if result < 0:
            return False
        if result == 0:
            return True


def search(puz, masks):
    """Return a solved mask list, or None if this branch is dead."""
    # MRV: undecided cell with the fewest candidates; ties go to the
    # cell touching the most inequalities (most constrained).
    best = -1
    best_key = None
    degree = puz.degree
    for cell, mask in enumerate(masks):
        count = mask.bit_count()
        if count > 1:
            key = (count, -degree[cell])
            if best_key is None or key < best_key:
                best = cell
                best_key = key
    if best < 0:
        return masks  # every cell is a singleton: solved
    remaining = masks[best]
    while remaining:
        bit = remaining & -remaining
        remaining ^= bit
        branch = masks[:]
        branch[best] = bit
        if propagate(puz, branch, [best]):
            solved = search(puz, branch)
            if solved is not None:
                return solved
    return None


def solve_one(n, givens, inequalities):
    puz = Puzzle(n, inequalities)
    masks = list(puz.bounds)
    for cell, value in enumerate(givens):
        if value:
            masks[cell] &= 1 << (value - 1)
    if not propagate(puz, masks, list(range(puz.cells))):
        raise ValueError("unsatisfiable puzzle")
    solved = search(puz, masks)
    if solved is None:
        raise ValueError("unsatisfiable puzzle")
    return [mask.bit_length() for mask in solved]


def solve_text(data):
    nums = list(map(int, data.split()))
    if not nums:
        return ""
    pos = 0
    total = nums[pos]
    pos += 1
    out_lines = []
    for _ in range(total):
        n = nums[pos]
        k = nums[pos + 1]
        pos += 2
        count = n * n
        givens = nums[pos:pos + count]
        pos += count
        inequalities = []
        for _ in range(k):
            r1, c1, r2, c2 = nums[pos:pos + 4]
            pos += 4
            inequalities.append((r1 * n + c1, r2 * n + c2))
        values = solve_one(n, givens, inequalities)
        for r in range(n):
            row = values[r * n:(r + 1) * n]
            out_lines.append(" ".join(map(str, row)))
    return "\n".join(out_lines) + ("\n" if out_lines else "")


def main():
    input_dir = os.environ.get("MAKEFUN_INPUT_DIR") or "/input"
    output_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    os.makedirs(output_dir, exist_ok=True)
    names = sorted(
        name for name in os.listdir(input_dir) if name.endswith(".in")
    )
    for name in names:
        with open(os.path.join(input_dir, name), "rb") as handle:
            data = handle.read()
        result = solve_text(data)
        out_name = name[:-3] + ".out"
        with open(os.path.join(output_dir, out_name), "w") as handle:
            handle.write(result)


if __name__ == "__main__":
    main()
