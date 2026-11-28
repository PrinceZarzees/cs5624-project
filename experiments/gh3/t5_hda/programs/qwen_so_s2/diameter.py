import sys
from collections import deque

def solve(adj, nodes, edge_list, params):
    max_distance = 0
    best_path = []
    for start in nodes:
        dist = {}
        pred = {}
        q = deque([start])
        dist[start] = 0
        pred[start] = None
        while q:
            u = q.popleft()
            for v in adj[u]:
                if v not in dist:
                    dist[v] = dist[u] + 1
                    pred[v] = u
                    q.append(v)
        current_max = 0
        farthest = start
        for node in dist:
            if dist[node] > current_max:
                current_max = dist[node]
                farthest = node
        if current_max > max_distance:
            max_distance = current_max
            path = []
            current = farthest
            while current is not None:
                path.append(current)
                current = pred[current]
            path.reverse()
            best_path = path
    return best_path

def make_params(rng, adj, nodes, edge_list):
    if not nodes:
        return None
    start = nodes[0]
    visited = set([start])
    q = deque([start])
    while q:
        u = q.popleft()
        for v in adj[u]:
            if v not in visited:
                visited.add(v)
                q.append(v)
    if len(visited) != len(nodes):
        return None
    return {}

def check(adj, nodes, edge_list, params, answer):
    from collections import deque
    def bfs(start):
        dist = {start: 0}
        q = deque([start])
        while q:
            u = q.popleft()
            for v in adj[u]:
                if v not in dist:
                    dist[v] = dist[u] + 1
                    q.append(v)
        return dist
    all_pairs = {u: bfs(u) for u in nodes}
    diameter = max(all_pairs[u][v] for u in nodes for v in nodes if u != v)
    if not answer:
        return (False, "empty answer")
    if len(answer) < 2:
        return (False, "path too short")
    a, b = answer[0], answer[-1]
    for i in range(len(answer) - 1):
        u, v = answer[i], answer[i+1]
        if v not in adj[u]:
            return (False, f"invalid edge between {u} and {v}")
    dist_ab = all_pairs[a][b]
    path_len = len(answer) - 1
    if path_len != dist_ab:
        return (False, f"wrong length: expected {dist_ab}, got {path_len}")
    if dist_ab != diameter:
        return (False, f"distance {dist_ab} not equal to diameter {diameter}")
    return (True, "valid")
