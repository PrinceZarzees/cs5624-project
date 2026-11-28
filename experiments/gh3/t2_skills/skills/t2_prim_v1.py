"""T2 'primitives' skill library, version 1 (frozen once used in a GPU job).

Generic graph building blocks for the no-NetworkX sandbox.  None of them solves
a benchmark task on its own; they are the pieces a solution is built from.
Pure Python, no imports beyond the standard library, every function takes the
adjacency dict first and never modifies it.  All run in well under a second on
2000-node sparse graphs (see test_libs.py).

Loaded in the sandbox by the harness `tool_preamble` with
    from t2_prim_v1 import *
so only the names in __all__ become visible to the model's code.
"""
from __future__ import annotations

import time as _time
from collections import deque as _deque

__all__ = [
    "adj_sets", "bfs_dist", "bfs_parents", "path_to", "dfs_parents",
    "component_labels", "components", "UnionFind", "degrees",
    "core_numbers", "degeneracy_order", "induced", "complement", "Budget",
]


def _check(adj):
    if not isinstance(adj, dict):
        raise TypeError("pass the adjacency dict first, e.g. bfs_dist(adj, source)")


def adj_sets(adj):
    """{node: set(neighbours)} copy of `adj`; edge test is `v in A[u]`."""
    _check(adj)
    return {v: set(nb) for v, nb in adj.items()}


def bfs_dist(adj, source):
    """Hop distances from `source`: {node: dist} for every node reachable from it."""
    _check(adj)
    dist = {source: 0}
    frontier = [source]
    d = 0
    while frontier:
        d += 1
        nxt = []
        for u in frontier:
            for w in adj.get(u, ()):
                if w not in dist:
                    dist[w] = d
                    nxt.append(w)
        frontier = nxt
    return dist


def bfs_parents(adj, source):
    """BFS from `source`: (dist, parent) dicts; parent[source] is None.

    Only reachable nodes appear.  Use path_to(parent, t) for a shortest path."""
    _check(adj)
    dist = {source: 0}
    parent = {source: None}
    q = _deque([source])
    while q:
        u = q.popleft()
        du = dist[u] + 1
        for w in adj.get(u, ()):
            if w not in dist:
                dist[w] = du
                parent[w] = u
                q.append(w)
    return dist, parent


def path_to(parent, target):
    """Walk a parent dict (from bfs_parents/dfs_parents) back from `target`.

    Returns [root, ..., target], or [] if `target` is not in `parent`."""
    if target not in parent:
        return []
    path = [target]
    seen = {target}
    while parent[path[-1]] is not None:
        p = parent[path[-1]]
        if p in seen:  # defensive: a malformed parent dict
            raise ValueError("parent dict contains a loop")
        seen.add(p)
        path.append(p)
    path.reverse()
    return path


def dfs_parents(adj, source):
    """Iterative DFS from `source` (no recursion limit).

    Returns (order, parent, depth): preorder list of reached nodes, the DFS-tree
    parent of each (parent[source] is None) and its tree depth."""
    _check(adj)
    parent = {source: None}
    depth = {source: 0}
    order = [source]
    stack = [(source, iter(adj.get(source, ())))]
    while stack:
        u, it = stack[-1]
        for w in it:
            if w not in parent:
                parent[w] = u
                depth[w] = depth[u] + 1
                order.append(w)
                stack.append((w, iter(adj.get(w, ()))))
                break
        else:
            stack.pop()
    return order, parent, depth


def component_labels(adj):
    """{node: component id}; ids are 0, 1, 2, ... in order of first appearance."""
    _check(adj)
    label = {}
    k = 0
    for s in adj:
        if s in label:
            continue
        label[s] = k
        stack = [s]
        while stack:
            u = stack.pop()
            for w in adj.get(u, ()):
                if w not in label:
                    label[w] = k
                    stack.append(w)
        k += 1
    return label


def components(adj):
    """List of connected components, each a list of nodes (isolated nodes included)."""
    groups = {}
    for v, c in component_labels(adj).items():
        groups.setdefault(c, []).append(v)
    return [groups[c] for c in sorted(groups)]


class UnionFind:
    """Disjoint sets with path halving and union by size.

    uf = UnionFind(nodes); uf.union(u, v) -> True if u, v were in different sets;
    uf.find(v); uf.same(u, v); uf.groups() -> list of lists; len(uf) = number of sets.
    Unknown items are added on first use."""

    def __init__(self, items=()):
        self.parent = {}
        self.size = {}
        self.count = 0
        for x in items:
            self.add(x)

    def add(self, x):
        if x not in self.parent:
            self.parent[x] = x
            self.size[x] = 1
            self.count += 1

    def find(self, x):
        if x not in self.parent:
            self.add(x)
            return x
        p = self.parent
        while p[x] != x:
            p[x] = p[p[x]]
            x = p[x]
        return x

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra == rb:
            return False
        if self.size[ra] < self.size[rb]:
            ra, rb = rb, ra
        self.parent[rb] = ra
        self.size[ra] += self.size[rb]
        self.count -= 1
        return True

    def same(self, a, b):
        return self.find(a) == self.find(b)

    def groups(self):
        out = {}
        for x in self.parent:
            out.setdefault(self.find(x), []).append(x)
        return list(out.values())

    def __len__(self):
        return self.count


def degrees(adj):
    """{node: number of distinct neighbours} (self-loops ignored)."""
    _check(adj)
    return {v: len(set(nb) - {v}) for v, nb in adj.items()}


def _peel(adj):
    """Matula-Beck bucket peeling: (order removed, core number)."""
    A = {v: set(nb) - {v} for v, nb in adj.items()}
    deg = {v: len(nb) for v, nb in A.items()}
    maxd = max(deg.values(), default=0)
    buckets = [set() for _ in range(maxd + 1)]
    for v, d in deg.items():
        buckets[d].add(v)
    removed = set()
    order = []
    core = {}
    k = 0
    d = 0
    for _ in range(len(A)):
        d = max(0, d - 1) if d > 0 else 0
        while not buckets[d]:
            d += 1
        v = buckets[d].pop()
        k = max(k, d)
        core[v] = k
        order.append(v)
        removed.add(v)
        for w in A[v]:
            if w not in removed:
                dw = deg[w]
                buckets[dw].discard(w)
                deg[w] = dw - 1
                buckets[dw - 1].add(w)
    return order, core


def core_numbers(adj):
    """k-core number of every node: {node: k} (largest k with v in the k-core)."""
    _check(adj)
    return _peel(adj)[1]


def degeneracy_order(adj):
    """Smallest-last order: repeatedly remove a minimum-degree node.

    Each node has at most `degeneracy` neighbours LATER in the order, where
    degeneracy = max(core_numbers(adj).values())."""
    _check(adj)
    return _peel(adj)[0]


def induced(adj, keep):
    """Induced subgraph on the nodes in `keep`: {node: set(neighbours in keep)}."""
    _check(adj)
    keep = set(keep)
    return {v: {w for w in adj.get(v, ()) if w in keep and w != v} for v in keep}


def complement(adj, keep=None, max_nodes=3000):
    """Complement graph (on `keep` if given): {node: set(non-neighbours)}.

    Quadratic size, so it refuses graphs with more than `max_nodes` nodes."""
    _check(adj)
    vs = list(adj) if keep is None else list(dict.fromkeys(keep))
    if len(vs) > max_nodes:
        raise ValueError("complement of %d nodes is too large (max_nodes=%d)"
                         % (len(vs), max_nodes))
    vset = set(vs)
    return {v: vset - set(adj.get(v, ())) - {v} for v in vs}


class Budget:
    """Wall-clock budget: b = Budget(20); loop while b.left() > 0; b.expired().

    Each sandbox run is killed at the time limit, so stop searches early and
    keep the best answer found so far."""

    def __init__(self, seconds):
        self.seconds = float(seconds)
        self.start = _time.monotonic()

    def elapsed(self):
        return _time.monotonic() - self.start

    def left(self):
        return self.seconds - self.elapsed()

    def expired(self):
        return self.left() <= 0
