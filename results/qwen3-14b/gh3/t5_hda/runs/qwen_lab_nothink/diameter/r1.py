from collections import deque

def solve(adj, nodes, edge_list, params):
    def bfs(start):
        dist = {node: -1 for node in nodes}
        dist[start] = 0
        q = deque([start])
        while q:
            u = q.popleft()
            for v in adj[u]:
                if dist[v] == -1:
                    dist[v] = dist[u] + 1
                    q.append(v)
        return dist

    max_dist = 0
    best_path = []
    for node in nodes:
        dist = bfs(node)
        current_max = max(dist.values())
        if current_max > max_dist:
            max_dist = current_max
            # Reconstruct path from node to farthest node
            farthest = [n for n in nodes if dist[n] == current_max][0]
            # BFS again to get the actual path
            path = []
            visited = {node: None}
            q = deque([node])
            while q:
                u = q.popleft()
                if u == farthest:
                    break
                for v in adj[u]:
                    if v not in visited:
                        visited[v] = u
                        q.append(v)
            # Reconstruct path
            path = []
            u = farthest
            while u is not None:
                path.append(u)
                u = visited[u]
            path.reverse()
            best_path = path
    return best_path
