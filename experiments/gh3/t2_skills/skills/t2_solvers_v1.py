"""T2 'solvers' skill library, version 1 (frozen once used in a GPU job).

Complete solvers for the five SEEN tasks: an upper-bound reference that acts
like a small graph library.  Pure Python, standard library only; every function
takes the adjacency dict first and never modifies it.

Loaded in the sandbox by the harness `tool_preamble` with
    from t2_solvers_v1 import *
"""
from __future__ import annotations

import time as _time

__all__ = ["shortest_path", "component_reps", "find_cycle", "diameter_path",
           "max_clique"]


def _check(adj):
    if not isinstance(adj, dict):
        raise TypeError("pass the adjacency dict first, e.g. shortest_path(adj, s, t)")


def _bfs(adj, s):
    dist = {s: 0}
    par = {s: None}
    frontier = [s]
    while frontier:
        nxt = []
        for u in frontier:
            du = dist[u] + 1
            for w in adj.get(u, ()):
                if w not in dist:
                    dist[w] = du
                    par[w] = u
                    nxt.append(w)
        frontier = nxt
    return dist, par


def _walk(par, t):
    path = [t]
    while par[path[-1]] is not None:
        path.append(par[path[-1]])
    path.reverse()
    return path


def shortest_path(adj, source, target):
    """A shortest (fewest edges) path [source, ..., target]; [] if none exists."""
    _check(adj)
    if source not in adj or target not in adj:
        return []
    if source == target:
        return [source]
    dist, par = _bfs(adj, source)
    return _walk(par, target) if target in par else []


def component_reps(adj):
    """One node from every connected component (isolated nodes included)."""
    _check(adj)
    seen = set()
    reps = []
    for s in adj:
        if s in seen:
            continue
        reps.append(s)
        seen.add(s)
        stack = [s]
        while stack:
            u = stack.pop()
            for w in adj.get(u, ()):
                if w not in seen:
                    seen.add(w)
                    stack.append(w)
    return reps


def find_cycle(adj):
    """One simple cycle as [a, b, c, ...] (closing edge implied); [] if the graph is a forest."""
    _check(adj)
    parent = {}
    depth = {}
    for root in adj:
        if root in parent:
            continue
        parent[root] = None
        depth[root] = 0
        stack = [(root, iter(adj.get(root, ())))]
        while stack:
            u, it = stack[-1]
            advanced = False
            for w in it:
                if w == u:
                    continue  # ignore self-loops
                if w not in parent:
                    parent[w] = u
                    depth[w] = depth[u] + 1
                    stack.append((w, iter(adj.get(w, ()))))
                    advanced = True
                    break
                if w != parent[u] and depth[w] < depth[u]:
                    # back edge u -> ancestor w: cycle w ... u
                    cyc = [u]
                    while cyc[-1] != w:
                        cyc.append(parent[cyc[-1]])
                    cyc.reverse()
                    if len(cyc) >= 3:
                        return cyc
            if not advanced:
                stack.pop()
    return []


def diameter_path(adj):
    """Exact diameter of a connected graph: a shortest path between two nodes
    that are farthest apart (its length = diameter).  Uses eccentricity bounds
    (Takes & Kosters), so usually needs only a few BFS runs."""
    _check(adj)
    vs = list(adj)
    if not vs:
        return []
    if len(vs) == 1:
        return [vs[0]]
    n = len(vs)
    lo = {v: 0 for v in vs}
    hi = {v: n for v in vs}
    cand = set(vs)
    best = (-1, None, None)  # (diameter lower bound, u, far node)
    deg = {v: len(adj[v]) for v in vs}
    pick_high = True
    while cand:
        if pick_high:
            v = max(cand, key=lambda x: (hi[x], deg[x]))
        else:
            v = min(cand, key=lambda x: (lo[x], -deg[x]))
        pick_high = not pick_high
        dist, _ = _bfs(adj, v)
        if len(dist) < n:
            raise ValueError("graph is not connected; diameter is infinite")
        ecc = max(dist.values())
        if ecc > best[0]:
            far = next(x for x, d in dist.items() if d == ecc)
            best = (ecc, v, far)
        cand.discard(v)
        lo[v] = hi[v] = ecc
        dlo = best[0]
        for w in list(cand):
            dw = dist[w]
            lo[w] = max(lo[w], ecc - dw, dw)
            hi[w] = min(hi[w], ecc + dw)
            if hi[w] <= dlo:  # w cannot be an end of a longer shortest path
                cand.discard(w)
        if dlo >= max((hi[w] for w in cand), default=-1):
            break
    _, u, far = best
    _, par = _bfs(adj, u)
    return _walk(par, far)


def max_clique(adj, time_limit=20.0):
    """A maximum clique (exact branch and bound with colouring bounds, run on
    each node's later neighbours in degeneracy order).  If `time_limit` seconds
    pass first, returns the largest clique found so far (then not proven)."""
    _check(adj)
    t0 = _time.monotonic()
    A = {v: set(nb) - {v} for v, nb in adj.items()}
    if not A:
        return []
    # degeneracy (smallest-last) order by bucket peeling
    deg = {v: len(nb) for v, nb in A.items()}
    maxd = max(deg.values())
    buckets = [set() for _ in range(maxd + 1)]
    for v, d in deg.items():
        buckets[d].add(v)
    removed = set()
    order = []
    core = {}
    d = k = 0
    for _ in range(len(A)):
        d = d - 1 if d > 0 else 0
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
    pos = {v: i for i, v in enumerate(order)}
    best = [next(iter(A))]
    # greedy start: for each node, greedily extend in its later neighbourhood
    for v in order:
        cl = [v]
        cand = {w for w in A[v] if pos[w] > pos[v]}
        while cand:
            w = max(cand, key=lambda x: len(A[x] & cand))
            cl.append(w)
            cand &= A[w]
        if len(cl) > len(best):
            best = cl
    timed_out = [False]

    def expand(R, P_bits, idx, bits_adj):
        # Tomita-style: colour the candidates greedily, branch from the highest colour.
        nonlocal best
        if timed_out[0]:
            return
        if _time.monotonic() - t0 > time_limit:
            timed_out[0] = True
            return
        # greedy colouring of P
        order_c = []
        colour_of = []
        uncoloured = P_bits
        c = 0
        while uncoloured:
            c += 1
            q = uncoloured
            while q:
                low = q & -q
                i = low.bit_length() - 1
                q &= ~low
                q &= ~bits_adj[i]
                uncoloured &= ~low
                order_c.append(i)
                colour_of.append(c)
        for j in range(len(order_c) - 1, -1, -1):
            if len(R) + colour_of[j] <= len(best):
                return
            i = order_c[j]
            R.append(idx[i])
            newP = P_bits & bits_adj[i]
            if newP:
                expand(R, newP, idx, bits_adj)
            elif len(R) > len(best):
                best = list(R)
            R.pop()
            P_bits &= ~(1 << i)
            if timed_out[0]:
                return

    for v in order:
        if timed_out[0]:
            break
        later = [w for w in A[v] if pos[w] > pos[v]]
        if len(later) + 1 <= len(best) or core[v] + 1 <= len(best):
            continue
        idx = later
        where = {w: i for i, w in enumerate(idx)}
        bits_adj = []
        for w in idx:
            b = 0
            for x in A[w]:
                j = where.get(x)
                if j is not None:
                    b |= 1 << j
            bits_adj.append(b)
        expand([v], (1 << len(idx)) - 1, idx, bits_adj)
    return list(best)
