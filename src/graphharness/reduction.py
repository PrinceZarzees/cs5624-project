"""Answer-preserving instance reductions for the ``reduced`` graph view.

For no-tools harnesses the whole graph has to be written into the prompt, which
does not fit for 2000-node graphs.  The ``reduced`` view lets the harness code
shrink the instance first, with reductions a programmer would apply before
solving, and tells the model what was done.  Each reduction is

* answer-preserving: every correct answer on the reduced graph is a correct
  answer on the original graph, and the optimum value is unchanged;
* as far as possible non-revealing: it does not hand the model the answer.
  Where a reduction does reveal (part of) the answer, ``reveals`` says so:
  ``"none"``, ``"decision"`` (a yes/no part of the answer is implied, a witness
  is still required) or ``"answer"`` (the whole answer is implied).

Per task:

shortest_path
    Keep the connected component(s) of source and target, iteratively drop
    degree-<=1 nodes other than source/target (a pendant node can never be an
    interior node of a simple path), then drop false twins (same neighbour set)
    beyond two per class (distances between kept nodes are unchanged).  Reveals
    the answer only if source and target are disconnected (never in our data,
    the generator picks reachable pairs).
reachability
    Keep the union of the components of source and target and drop surplus
    false twins (connectivity unchanged).  No pendant pruning: on a tree
    component pruning would leave s and t isolated exactly when they are
    disconnected, which would reveal the answer.  The union is consistent with
    both answers, so ``reveals="none"``.
cycle_detection
    The 2-core (iteratively remove degree-<=1 nodes; no cycle node is ever
    removed).  A non-empty 2-core always contains a cycle, so this reveals the
    yes/no decision (``"decision"``; the model must still write down a valid
    cycle), and an empty 2-core reveals the full answer ``[]`` (``"answer"``).
    This is standard preprocessing; flag it when reporting results.
max_clique
    Greedy lower bound ``lb``; keep nodes with core number >= lb-1 (every
    clique of size >= lb lies in the (lb-1)-core), split into connected
    components and drop components with fewer than lb nodes.  ``lb`` is not
    shown.  Reveals the answer only when what remains is a single complete
    graph.
diameter
    Drop false twins beyond two per class, repeated until stable.  Twins have
    identical distances to every other node, so all distances between kept
    nodes and the diameter are unchanged, and a diameter path of the reduced
    graph is one of the original graph.  Components are rendered separately.
connected_components and every other task
    No reduction: splitting into components IS the answer.
"""

from __future__ import annotations

from collections import defaultdict

import networkx as nx

REDUCTION_NOTES = {
    "shortest_path": (
        "Only the connected component(s) containing the source and the target are "
        "kept. Nodes of degree <= 1 (other than the source and target) were removed "
        "repeatedly, because they cannot lie inside a simple path, and among nodes "
        "with exactly the same neighbours at most two were kept. Every shortest path "
        "of this reduced graph is a shortest path of the original graph."),
    "reachability": (
        "Only the nodes in the same connected component as the source or as the "
        "target are kept (whether that is one component or two is for you to "
        "decide), and among nodes with exactly the same neighbours at most two were "
        "kept. Connectivity between the remaining nodes is unchanged."),
    "cycle_detection": (
        "Nodes of degree <= 1 were removed repeatedly (the 2-core). This never "
        "removes a node that lies on a cycle, so the original graph has a cycle "
        "exactly when this reduced graph has one, and any cycle here is a cycle "
        "of the original graph."),
    "max_clique": (
        "Nodes that cannot belong to a maximum clique were removed (k-core pruning "
        "with a lower bound on the clique size), and the rest is split into its "
        "connected components; components too small to beat that bound were "
        "dropped. A maximum clique of the original graph lies entirely inside one "
        "of the components below."),
    "diameter": (
        "Among nodes with exactly the same neighbours at most two were kept. Such "
        "nodes have identical distances to all other nodes, so all distances "
        "between the remaining nodes and the diameter are unchanged."),
}


def _graph(g: dict) -> nx.Graph:
    G = nx.Graph()
    G.add_nodes_from(g["nodes"])
    G.add_edges_from((e[0], e[1]) for e in g["edges"])
    return G


def _prune_low_degree(G: nx.Graph, keep: set) -> nx.Graph:
    """Iteratively remove degree<=1 nodes that are not in ``keep``."""
    H = G.copy()
    stack = [v for v in H if H.degree(v) <= 1 and v not in keep]
    while stack:
        v = stack.pop()
        if v not in H or v in keep or H.degree(v) > 1:
            continue
        nbrs = list(H[v])
        H.remove_node(v)
        for u in nbrs:
            if u not in keep and H.degree(u) <= 1:
                stack.append(u)
    return H


def _drop_twins(G: nx.Graph, protect: set, order: dict, keep_per_class: int = 2) -> nx.Graph:
    """Remove false twins (equal open neighbourhoods) beyond ``keep_per_class``.

    Repeated until no class has surplus members.  Nodes in ``protect`` are never
    removed (and still count towards their class).  Isolated nodes are left alone.
    """
    H = G.copy()
    while True:
        classes: dict[frozenset, list] = defaultdict(list)
        for v in H:
            if H.degree(v) > 0:
                classes[frozenset(H[v])].append(v)
        remove = []
        for members in classes.values():
            if len(members) <= keep_per_class:
                continue
            members.sort(key=lambda v: (v not in protect, order.get(v, 0)))
            remove.extend(v for v in members[keep_per_class:] if v not in protect)
        if not remove:
            return H
        H.remove_nodes_from(remove)


def greedy_clique_lower_bound(G: nx.Graph) -> int:
    """Size of a greedily grown clique (best over all start nodes)."""
    if G.number_of_nodes() == 0:
        return 0
    best = 1
    deg = dict(G.degree())
    for v in G:
        if deg[v] + 1 <= best:
            continue
        clique = [v]
        cand = sorted(G[v], key=lambda u: -deg[u])
        for u in cand:
            if all(G.has_edge(u, w) for w in clique):
                clique.append(u)
        best = max(best, len(clique))
    return best


def _components(H: nx.Graph, order: dict) -> list[list]:
    comps = [sorted(c, key=lambda v: order.get(v, 0)) for c in nx.connected_components(H)]
    comps.sort(key=lambda c: order.get(c[0], 0))
    return comps


def reduce_graph(record: dict) -> dict:
    """Return ``{"components": [[nodes], ...] | None, "graph": nx.Graph, "stats": {...}}``.

    ``components`` is None when the reduced graph is rendered as one piece.
    """
    task = record.get("task", "")
    g = record["graph"]
    G = _graph(g)
    order = {v: i for i, v in enumerate(g["nodes"])}
    params = record.get("params") or {}
    reduction = "none"
    reveals = "none"
    components = None

    if g.get("directed") or record.get("graphs"):
        H = G
    elif task in {"shortest_path", "reachability"} and params.get("source") in G \
            and params.get("target") in G:
        s, t = params["source"], params["target"]
        keep_nodes = nx.node_connected_component(G, s) | nx.node_connected_component(G, t)
        H = G.subgraph(keep_nodes).copy()
        if task == "shortest_path":
            H = _prune_low_degree(H, {s, t})
            H = _drop_twins(H, {s, t}, order)
            reduction = "st_components+pendant_prune+twins"
            reveals = "none" if nx.has_path(G, s, t) else "answer"
        else:
            H = _drop_twins(H, {s, t}, order)
            reduction = "st_components+twins"
        # one piece: splitting would show whether s and t are connected
    elif task == "cycle_detection":
        H = nx.k_core(G, 2).copy()
        reduction = "2core"
        reveals = "answer" if H.number_of_nodes() == 0 else "decision"
        components = _components(H, order)
    elif task == "max_clique":
        lb = greedy_clique_lower_bound(G)
        core = nx.core_number(G) if G.number_of_edges() else {v: 0 for v in G}
        H = G.subgraph([v for v in G if core[v] >= lb - 1]).copy()
        components = [c for c in _components(H, order) if len(c) >= lb]
        H = H.subgraph([v for c in components for v in c]).copy()
        reduction = "kcore_lb+components"
        n_h = H.number_of_nodes()
        if len(components) == 1 and H.number_of_edges() == n_h * (n_h - 1) // 2:
            reveals = "answer"
    elif task == "diameter":
        H = _drop_twins(G, set(), order)
        reduction = "twins+components"
        components = _components(H, order)
    else:
        H = G

    stats = {
        "reduction": reduction,
        "reveals": reveals,
        "nodes_before": G.number_of_nodes(),
        "edges_before": G.number_of_edges(),
        "nodes_after": H.number_of_nodes(),
        "edges_after": H.number_of_edges(),
        "components_after": len(components) if components is not None else None,
    }
    return {"graph": H, "components": components, "stats": stats, "order": order}


def _render_piece(H: nx.Graph, nodes: list, style: str) -> list[str]:
    sub = H.subgraph(nodes)
    pos = {v: i for i, v in enumerate(nodes)}
    lines = []
    if style == "adjacency_list":
        lines.append("Each line lists a node and its neighbors:")
        for v in nodes:
            nbrs = ", ".join(str(x) for x in sorted(sub[v], key=str))
            lines.append(f"{v}: {nbrs}" if nbrs else f"{v}: (no neighbors)")
    else:
        lines.append("Nodes: " + ", ".join(str(v) for v in nodes))
        lines.append("Edges (one per line, 'u - v'):")
        edges = sorted(((u, v) if pos[u] <= pos[v] else (v, u) for u, v in sub.edges()),
                       key=lambda e: (pos[e[0]], pos[e[1]]))
        lines += [f"{u} - {v}" for u, v in edges]
    return lines


def render_reduced(record: dict, style: str = "adjacency_list") -> tuple[str, dict]:
    """Text of the reduced graph plus reduction statistics."""
    red = reduce_graph(record)
    H, comps, stats, order = red["graph"], red["components"], red["stats"], red["order"]
    task = record.get("task", "")
    head = [
        f"The original graph is undirected with {stats['nodes_before']} nodes and "
        f"{stats['edges_before']} edges.",
    ]
    if stats["reduction"] == "none":
        head.append("It is shown in full (no reduction applies to this task).")
        nodes = sorted(H.nodes, key=lambda v: order.get(v, 0))
        body = _render_piece(H, nodes, style)
        return "\n".join(head + body), stats
    head.append("Reduction applied by the harness before showing it to you: "
                + REDUCTION_NOTES.get(task, "") )
    head.append(f"Reduced graph: {stats['nodes_after']} nodes and {stats['edges_after']} edges. "
                "Node ids are the original ids; answer with them.")
    if H.number_of_nodes() == 0:
        head.append("The reduced graph is empty.")
        return "\n".join(head), stats
    body: list[str] = []
    if comps is None:
        nodes = sorted(H.nodes, key=lambda v: order.get(v, 0))
        body = _render_piece(H, nodes, style)
    else:
        head.append(f"It has {len(comps)} connected component(s), shown separately.")
        for i, comp in enumerate(comps, 1):
            sub_m = H.subgraph(comp).number_of_edges()
            body.append(f"\nComponent {i} ({len(comp)} nodes, {sub_m} edges):")
            body += _render_piece(H, comp, style)
    return "\n".join(head + body), stats
