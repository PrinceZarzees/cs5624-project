"""Synthetic graph generators.

Three random graph families are used, as in the project plan:
Erdos-Renyi ("er"), Barabasi-Albert ("ba") and Watts-Strogatz ("ws").
Some tasks need a special shape (e.g. several components, or a 50/50 mix of
graphs with and without cycles), so ``make_graph_for_task`` adds that on top.

After a graph is built, its nodes are relabeled with random integer ids and its
edge order is shuffled. This stops the agent (and the harness optimizer) from
learning shortcuts like "the answer nodes are 0..5" on small graphs.
"""

from __future__ import annotations

import random

import networkx as nx

FAMILIES = ("er", "ba", "ws")


def _seed(rng: random.Random) -> int:
    return rng.randrange(2**31)


def base_graph(n: int, family: str, rng: random.Random) -> nx.Graph:
    """A sparse random graph with n nodes from one family."""
    if n <= 0:
        raise ValueError("n must be positive")
    if n == 1:
        G = nx.Graph()
        G.add_node(0)
        return G
    if family == "er":
        avg_degree = rng.uniform(1.5, 4.0)
        p = min(0.5, avg_degree / (n - 1))  # cap keeps tiny graphs from being complete
        return nx.fast_gnp_random_graph(n, p, seed=_seed(rng))
    if family == "ba":
        m = rng.randint(1, min(3, n - 1))
        return nx.barabasi_albert_graph(n, m, seed=_seed(rng))
    if family == "ws":
        k = rng.choice([2, 4, 6])
        half = n // 2
        k = min(k, max(2, half - half % 2))  # even, and small enough to stay sparse
        if k >= n:
            return nx.path_graph(n)
        p = rng.uniform(0.05, 0.3)
        return nx.watts_strogatz_graph(n, k, p, seed=_seed(rng))
    raise ValueError(f"unknown family {family!r}")


def ensure_connected(G: nx.Graph, rng: random.Random) -> nx.Graph:
    """Join all components into one by adding one random edge between them."""
    comps = [sorted(c) for c in nx.connected_components(G)]
    rng.shuffle(comps)
    for a, b in zip(comps, comps[1:]):
        G.add_edge(rng.choice(a), rng.choice(b))
    return G


def random_tree(n: int, rng: random.Random) -> nx.Graph:
    """A uniformly random tree on n nodes (random Pruefer sequence)."""
    if n == 1:
        G = nx.Graph()
        G.add_node(0)
        return G
    if n == 2:
        return nx.path_graph(2)
    seq = [rng.randrange(n) for _ in range(n - 2)]
    return nx.from_prufer_sequence(seq)


def graph_with_components(n: int, n_comps: int, rng: random.Random) -> nx.Graph:
    """A graph with exactly ``n_comps`` connected components (n_comps <= n)."""
    n_comps = max(1, min(n_comps, n))
    # split n into n_comps positive parts
    cuts = sorted(rng.sample(range(1, n), n_comps - 1)) if n_comps > 1 else []
    sizes = [b - a for a, b in zip([0] + cuts, cuts + [n])]
    G = nx.Graph()
    offset = 0
    for size in sizes:
        part = ensure_connected(base_graph(size, rng.choice(FAMILIES), rng), rng)
        G.add_edges_from((u + offset, v + offset) for u, v in part.edges)
        G.add_nodes_from(v + offset for v in part.nodes)
        offset += size
    return G


def graph_with_balanced_components(n: int, n_comps: int, rng: random.Random,
                                   min_frac: float = 0.25) -> nx.Graph:
    """Like ``graph_with_components`` but every component has at least
    ``max(2, min_frac * n / n_comps)`` nodes, so no component is a tiny
    giveaway (used by reachability queries across components)."""
    n_comps = max(1, min(n_comps, n // 2))
    if n_comps == 1:
        return ensure_connected(base_graph(n, rng.choice(FAMILIES), rng), rng)
    m = max(2, int(min_frac * n / n_comps))
    rest = n - m * n_comps
    cuts = sorted(rng.randint(0, rest) for _ in range(n_comps - 1))
    sizes = [m + b - a for a, b in zip([0] + cuts, cuts + [rest])]
    G = nx.Graph()
    offset = 0
    for size in sizes:
        part = ensure_connected(base_graph(size, rng.choice(FAMILIES), rng), rng)
        G.add_edges_from((u + offset, v + offset) for u, v in part.edges)
        G.add_nodes_from(v + offset for v in part.nodes)
        offset += size
    return G


def plant_clique(G: nx.Graph, k: int, rng: random.Random) -> nx.Graph:
    nodes = rng.sample(sorted(G.nodes), k)
    G.add_edges_from((a, b) for i, a in enumerate(nodes) for b in nodes[i + 1:])
    return G


def relabel_randomly(G: nx.Graph, rng: random.Random) -> nx.Graph:
    """Give nodes random distinct integer ids in [0, 10*n)."""
    n = G.number_of_nodes()
    new_ids = rng.sample(range(10 * max(n, 1)), n)
    old = sorted(G.nodes)
    H = nx.relabel_nodes(G, dict(zip(old, new_ids)), copy=True)
    return H


def make_graph_for_task(task: str, n: int, rng: random.Random) -> tuple[nx.Graph, dict]:
    """Build a graph shaped for ``task``. Returns (graph, info about how it was made)."""
    family = rng.choice(FAMILIES)
    info: dict = {"family": family}

    if task in ("shortest_path", "diameter", "common_neighbors"):
        G = ensure_connected(base_graph(n, family, rng), rng)
        if task == "common_neighbors" and n >= 3:
            u, v, w = rng.sample(sorted(G.nodes), 3)
            G.add_edge(u, w)
            G.add_edge(v, w)

    elif task == "connected_components":
        n_comps = rng.randint(1, max(1, min(12, n // 3)))
        G = graph_with_components(n, n_comps, rng)
        info = {"family": "mixed", "n_components": n_comps}

    elif task == "cycle_detection":
        # half the graphs have no cycle (a tree); the other half are a tree
        # with a few extra edges, so the cycle is hidden in a mostly tree-like graph
        G = random_tree(n, rng)
        extra = 0
        if n >= 3 and rng.random() < 0.5:
            extra = rng.randint(1, 3)
            tries = 0
            while extra > 0 and tries < 100:
                a, b = rng.sample(range(n), 2)
                if not G.has_edge(a, b):
                    G.add_edge(a, b)
                    extra -= 1
                tries += 1
        info = {"family": "tree", "extra_edges": G.number_of_edges() - (n - 1)}

    elif task == "reachability":
        # always 2-4 sizeable components (1 for n < 4), so the answer depends on
        # the query pair, not on whether the graph is connected
        n_comps = rng.randint(2, 4) if n >= 4 else 1
        G = graph_with_balanced_components(n, n_comps, rng)
        info = {"family": "mixed", "n_components": nx.number_connected_components(G)}

    elif task == "max_clique":
        G = base_graph(n, family, rng)
        if n >= 3 and rng.random() < 0.5:
            k = rng.randint(3, min(n, 10))
            plant_clique(G, k, rng)
            info["planted_clique"] = k

    elif task in ("max_independent_set", "min_vertex_cover"):
        G = ensure_connected(base_graph(n, family, rng), rng)

    elif task == "hamiltonian_path":
        if n <= 2 or rng.random() < 0.5:
            G = nx.path_graph(n) if n > 0 else nx.Graph()
            if n > 2 and n <= 100:
                for _ in range(rng.randint(0, 3)):
                    a, b = rng.sample(range(n), 2)
                    if not G.has_edge(a, b):
                        G.add_edge(a, b)
            info = {"family": "path", "has_hamiltonian_path": True}
        else:
            # Two disconnected path components: no Hamiltonian path.
            cut = rng.randint(1, n - 1)
            G = nx.disjoint_union(nx.path_graph(cut), nx.path_graph(n - cut))
            info = {"family": "disconnected", "has_hamiltonian_path": False}

    else:
        G = base_graph(n, family, rng)

    return relabel_randomly(G, rng), info


def graph_to_json(G: nx.Graph, rng: random.Random | None = None) -> dict:
    """Store a graph as plain lists. Edge order is shuffled if rng is given.

    Optional node/edge attributes are stored in side lists so old records stay
    compatible and arbitrary labels/weights survive JSON.
    """
    edges = [[u, v] for u, v in G.edges]
    if rng is not None:
        rng.shuffle(edges)
        for e in edges:
            if rng.random() < 0.5:
                e.reverse()
    out = {"directed": G.is_directed(), "nodes": sorted(G.nodes, key=str), "edges": edges}
    node_attrs = [[v, dict(d)] for v, d in G.nodes(data=True) if d]
    edge_attrs = [[u, v, dict(d)] for u, v, d in G.edges(data=True) if d]
    if node_attrs:
        out["node_attrs"] = node_attrs
    if edge_attrs:
        out["edge_attrs"] = edge_attrs
    return out


def graph_from_json(g: dict) -> nx.Graph:
    G = nx.DiGraph() if g.get("directed") else nx.Graph()
    G.add_nodes_from(g["nodes"])
    G.add_edges_from(tuple(e) for e in g["edges"])
    for node, attrs in g.get("node_attrs", []):
        G.nodes[node].update(attrs)
    for u, v, attrs in g.get("edge_attrs", []):
        G.edges[u, v].update(attrs)
    return G
