from collections import deque

def solve(adj, nodes, edge_list, params):
    def bfs(start):
        dist = {start: 0}
        pred = {start: None}
        q = deque([start])
        while q:
            u = q.popleft()
            for v in adj[u]:
                if v not in dist:
                    dist[v] = dist[u] + 1
                    pred[v] = u
                    q.append(v)
        return dist, pred

    diameter = 0
    best_pair = (None, None)
    for start in nodes:
        dist, pred = bfs(start)
        max_dist = max(dist.values())
        if max_dist > diameter:
            diameter = max_dist
            for node, d in dist.items():
                if d == max_dist:
                    farthest_node = node
                    break
            best_pair = (start, farthest_node)
    u, v = best_pair
    dist, pred = bfs(u)
    path = []
    current = v
    while current is not None:
        path.append(current)
        current = pred[current]
    path.reverse()
    return path
