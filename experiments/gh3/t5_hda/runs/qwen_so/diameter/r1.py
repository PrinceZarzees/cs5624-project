from collections import deque

def solve(adj, nodes, edge_list, params):
    if not nodes:
        return []
    max_distance = 0
    best_u = None
    best_v = None
    best_predecessors = None

    for u in nodes:
        distances = {}
        predecessors = {}
        queue = deque([u])
        distances[u] = 0
        predecessors[u] = None
        while queue:
            node = queue.popleft()
            for neighbor in adj[node]:
                if neighbor not in distances:
                    distances[neighbor] = distances[node] + 1
                    predecessors[neighbor] = node
                    queue.append(neighbor)
        # Find the node v with maximum distance from u
        current_max = max(distances.values())
        if current_max > max_distance:
            max_distance = current_max
            # Find any node with this distance
            for v in nodes:
                if distances[v] == current_max:
                    best_u = u
                    best_v = v
                    best_predecessors = predecessors
                    break

    # Reconstruct the path from best_u to best_v
    if best_u is None or best_v is None:
        return []
    path = []
    current = best_v
    while current is not None:
        path.append(current)
        current = best_predecessors.get(current, None)
    path.reverse()
    return path

def make_params(rng, adj, nodes, edge_list):
    # Check if graph is connected
    if not nodes:
        return None
    start = rng.choice(nodes)
    visited = set()
    queue = [start]
    while queue:
        node = queue.pop()
        if node in visited:
            continue
        visited.add(node)
        for neighbor in adj[node]:
            if neighbor not in visited:
                queue.append(neighbor)
    if len(visited) != len(nodes):
        return None
    return {}

def check(adj, nodes, edge_list, params, answer):
    from itertools import product
    import collections

    def bfs(start):
        dist = {start: 0}
        queue = collections.deque([start])
        while queue:
            node = queue.popleft()
            for neighbor in adj[node]:
                if neighbor not in dist:
                    dist[neighbor] = dist[node] + 1
                    queue.append(neighbor)
        return dist

    all_distances = {}
    for u in nodes:
        dist = bfs(u)
        for v in nodes:
            all_distances[(u, v)] = dist[v]

    diameter = max(all_distances.values())
    diameter_pairs = [(u, v) for u, v in product(nodes, repeat=2) if all_distances[(u, v)] == diameter]

    if not answer:
        if len(nodes) == 1:
            return (True, "single node")
        else:
            return (False, "empty answer but graph has more than one node")

    for i in range(len(answer) - 1):
        u = answer[i]
        v = answer[i + 1]
        if v not in adj[u]:
            return (False, f"edge {u}-{v} not present in the graph")

    start = answer[0]
    end = answer[-1]
    dist_start_end = all_distances[(start, end)]
    if len(answer) - 1 != dist_start_end:
        return (False, f"path length {len(answer)-1} != distance {dist_start_end}")

    if (start, end) not in diameter_pairs and (end, start) not in diameter_pairs:
        return (False, f"start and end are not a diameter pair")

    return (True, "valid answer")
