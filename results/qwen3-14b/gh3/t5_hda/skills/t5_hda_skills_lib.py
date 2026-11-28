"""Model-written solvers (HDA, frozen from results/qwen3-14b/gh3/t5_hda/programs/qwen_lab).
Program sources are embedded verbatim; only the wrappers below are hand-written.
"""
_SRC = {
 "shortest_path": "from collections import deque\n\ndef solve(adj, nodes, edge_list, params):\n    source = params['source']\n    target = params['target']\n    if source == target:\n        return [source]\n    visited = {source}\n    parent = {}\n    queue = deque([source])\n    while queue:\n        current = queue.popleft()\n        for neighbor in adj[current]:\n            if neighbor not in visited:\n                visited.add(neighbor)\n                parent[neighbor] = current\n                queue.append(neighbor)\n                if neighbor == target:\n                    path = [target]\n                    while path[-1] != source:\n                        path.append(parent[path[-1]])\n                    return path[::-1]\n    return []\n",
 "connected_components": "from collections import deque\n\ndef solve(adj, nodes, edge_list, params):\n    visited = set()\n    result = []\n    for node in nodes:\n        if node not in visited:\n            queue = deque([node])\n            visited.add(node)\n            while queue:\n                current = queue.popleft()\n                for neighbor in adj[current]:\n                    if neighbor not in visited:\n                        visited.add(neighbor)\n                        queue.append(neighbor)\n            result.append(node)\n    return result\n",
 "cycle_detection": "def solve(adj, nodes, edge_list, params):\n    visited = set()\n    for node in nodes:\n        if node not in visited:\n            stack = [(node, None, False)]\n            current_path = set()\n            parent_map = {}\n            while stack:\n                current, parent, is_processed = stack.pop()\n                if is_processed:\n                    current_path.remove(current)\n                    continue\n                if current in visited:\n                    continue\n                visited.add(current)\n                current_path.add(current)\n                parent_map[current] = parent\n                stack.append((current, parent, True))\n                for neighbor in adj[current]:\n                    if neighbor == parent:\n                        continue\n                    if neighbor in current_path:\n                        cycle = [current]\n                        temp = current\n                        while temp != neighbor:\n                            temp = parent_map[temp]\n                            cycle.append(temp)\n                        cycle.reverse()\n                        return cycle\n                    else:\n                        stack.append((neighbor, current, False))\n    return []\n",
 "diameter": "from collections import deque\n\ndef solve(adj, nodes, edge_list, params):\n    def bfs_distances(start):\n        dist = {start: 0}\n        queue = deque([start])\n        while queue:\n            current = queue.popleft()\n            for neighbor in adj[current]:\n                if neighbor not in dist:\n                    dist[neighbor] = dist[current] + 1\n                    queue.append(neighbor)\n        return dist\n\n    def bfs_parents(start):\n        parent = {start: None}\n        queue = deque([start])\n        while queue:\n            current = queue.popleft()\n            for neighbor in adj[current]:\n                if neighbor not in parent:\n                    parent[neighbor] = current\n                    queue.append(neighbor)\n        return parent\n\n    max_dist = 0\n    u, v = None, None\n    for node in nodes:\n        dist = bfs_distances(node)\n        current_max = max(dist.values())\n        if current_max > max_dist:\n            max_dist = current_max\n            for k, val in dist.items():\n                if val == current_max:\n                    u = node\n                    v = k\n                    break\n    if max_dist == 0:\n        return [nodes[0]]\n    parent = bfs_parents(u)\n    path = []\n    current = v\n    while current is not None:\n        path.append(current)\n        current = parent[current]\n    path.reverse()\n    return path\n",
 "max_clique": "def solve(adj, nodes, edge_list, params):\n    # Precompute adjacency sets for faster neighbor lookups\n    adj_sets = {node: set(neighbors) for node, neighbors in adj.items()}\n    # Sort nodes by degree descending to prioritize more connected nodes\n    nodes_sorted = sorted(nodes, key=lambda x: len(adj_sets[x]), reverse=True)\n    best_clique = []\n\n    def backtrack(current_clique, candidates):\n        nonlocal best_clique\n        # Update best_clique if current is larger\n        if len(current_clique) > len(best_clique):\n            best_clique = current_clique.copy()\n        # Prune if the current path cannot yield a better solution\n        if len(current_clique) + len(candidates) <= len(best_clique):\n            return\n        # Generate candidates in the order of sorted nodes\n        candidates_sorted = [node for node in nodes_sorted if node in candidates]\n        for node in candidates_sorted:\n            if not current_clique:\n                new_candidates = adj_sets[node]\n            else:\n                can_add = True\n                for v in current_clique:\n                    if node not in adj_sets[v]:\n                        can_add = False\n                        break\n                if not can_add:\n                    continue\n                new_candidates = candidates.intersection(adj_sets[node])\n            # Recurse with the new node and updated candidates\n            current_clique.append(node)\n            backtrack(current_clique, new_candidates)\n            current_clique.pop()\n\n    # Start the backtracking with all nodes as possible candidates\n    backtrack([], set(nodes_sorted))\n    return best_clique\n"
}


_SOLVERS = {}


def _solver(task):
    f = _SOLVERS.get(task)
    if f is None:
        ns = {"__name__": "hda_" + task}
        exec(compile(_SRC[task], "hda_" + task + ".py", "exec"), ns)
        f = _SOLVERS[task] = ns["solve"]
    return f


def _call(task, adj, params):
    a = {v: list(nb) for v, nb in adj.items()}
    nodes = list(a)
    idx = {v: i for i, v in enumerate(nodes)}
    edges = [(u, v) for u in nodes for v in a[u] if idx[u] < idx[v]]
    return _solver(task)(a, nodes, edges, dict(params))


def _as_list(r):
    return [] if r is None else list(r)


def shortest_path(adj, source, target):
    """A shortest (fewest edges) path [source, ..., target]; [] if none exists."""
    return _as_list(_call("shortest_path", adj, {"source": source, "target": target}))


def component_reps(adj):
    """One node from every connected component (isolated nodes included)."""
    return _as_list(_call("connected_components", adj, {}))


def find_cycle(adj):
    """One simple cycle as [a, b, c, ...] (closing edge implied); [] if the graph is a forest."""
    return _as_list(_call("cycle_detection", adj, {}))


def diameter_path(adj):
    """Shortest path between two farthest-apart nodes of a connected graph."""
    return _as_list(_call("diameter", adj, {}))


def max_clique(adj, time_limit=20.0):
    """A maximum clique (model-written search)."""
    return _as_list(_call("max_clique", adj, {}))


__all__ = ["shortest_path", "component_reps", "find_cycle", "diameter_path", "max_clique"]
