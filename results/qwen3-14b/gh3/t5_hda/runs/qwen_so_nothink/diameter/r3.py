import collections

def solve(adj, nodes, edge_list, params):
    def bfs(start):
        dist = {node: -1 for node in nodes}
        dist[start] = 0
        q = collections.deque([start])
        while q:
            u = q.popleft()
            for v in adj[u]:
                if dist[v] == -1:
                    dist[v] = dist[u] + 1
                    q.append(v)
        return dist

    max_dist = 0
    far_node = None
    for node in nodes:
        dist = bfs(node)
        current_max = max(dist.values())
        if current_max > max_dist:
            max_dist = current_max
            far_node = node

    # Find the node farthest from far_node
    dist = bfs(far_node)
    farthest = max(dist, key=lambda x: dist[x])
    
    # Reconstruct shortest path between far_node and farthest
    def get_path(start, end):
        prev = {}
        q = collections.deque([start])
        prev[start] = None
        while q:
            u = q.popleft()
            if u == end:
                break
            for v in adj[u]:
                if v not in prev:
                    prev[v] = u
                    q.append(v)
        # Reconstruct path
        path = []
        curr = end
        while curr is not None:
            path.append(curr)
            curr = prev.get(curr)
        return path[::-1]

    return get_path(far_node, farthest)

def make_params(rng, adj, nodes, edge_list):
    # Check if the graph is connected
    def is_connected():
        visited = set()
        q = collections.deque([nodes[0]])
        visited.add(nodes[0])
        while q:
            u = q.popleft()
            for v in adj[u]:
                if v not in visited:
                    visited.add(v)
                    q.append(v)
        return len(visited) == len(nodes)
    if not is_connected():
        return None
    return {}

def check(adj, nodes, edge_list, params, answer):
    # Brute-force check for small graphs
    def bfs(start):
        dist = {node: -1 for node in nodes}
        dist[start] = 0
        q = collections.deque([start])
        while q:
            u = q.popleft()
            for v in adj[u]:
                if dist[v] == -1:
                    dist[v] = dist[u] + 1
                    q.append(v)
        return dist

    max_dist = 0
    for u in nodes:
        for v in nodes:
            if u != v:
                dist = bfs(u)
                max_dist = max(max_dist, dist[v])
    
    # Check if answer is a valid shortest path
    if not answer:
        return (False, "Empty answer for non-empty graph")
    if len(answer) < 2:
        return (False, "Path must have at least two nodes")
    if answer[0] not in nodes or answer[-1] not in nodes:
        return (False, "Path starts or ends with invalid node")
    
    # Check if answer is a valid path
    for i in range(len(answer) - 1):
        if answer[i+1] not in adj[answer[i]]:
            return (False, "Invalid edge in path")
    
    # Check if path length matches max distance
    dist = bfs(answer[0])
    if dist[answer[-1]] != len(answer) - 1:
        return (False, "Path is not shortest path")
    
    # Check if path length is the maximum possible
    for u in nodes:
        for v in nodes:
            if u != v:
                dist_u = bfs(u)
                if dist_u[v] > len(answer) - 1:
                    return (False, "Path is not of maximum possible length")
    
    return (True, "Correct answer")
