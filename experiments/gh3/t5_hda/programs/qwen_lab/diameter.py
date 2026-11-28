from collections import deque

def solve(adj, nodes, edge_list, params):
    def bfs_distances(start):
        dist = {start: 0}
        queue = deque([start])
        while queue:
            current = queue.popleft()
            for neighbor in adj[current]:
                if neighbor not in dist:
                    dist[neighbor] = dist[current] + 1
                    queue.append(neighbor)
        return dist

    def bfs_parents(start):
        parent = {start: None}
        queue = deque([start])
        while queue:
            current = queue.popleft()
            for neighbor in adj[current]:
                if neighbor not in parent:
                    parent[neighbor] = current
                    queue.append(neighbor)
        return parent

    max_dist = 0
    u, v = None, None
    for node in nodes:
        dist = bfs_distances(node)
        current_max = max(dist.values())
        if current_max > max_dist:
            max_dist = current_max
            for k, val in dist.items():
                if val == current_max:
                    u = node
                    v = k
                    break
    if max_dist == 0:
        return [nodes[0]]
    parent = bfs_parents(u)
    path = []
    current = v
    while current is not None:
        path.append(current)
        current = parent[current]
    path.reverse()
    return path
