from collections import deque

def solve(adj, nodes, edge_list, params):
    source = params['source']
    target = params['target']
    if source == target:
        return [source]
    visited = {source}
    parent = {}
    queue = deque([source])
    while queue:
        node = queue.popleft()
        for neighbor in adj[node]:
            if neighbor not in visited:
                visited.add(neighbor)
                parent[neighbor] = node
                queue.append(neighbor)
                if neighbor == target:
                    path = [target]
                    while path[-1] != source:
                        path.append(parent[path[-1]])
                    return path[::-1]
    return []

def make_params(rng, adj, nodes, edge_list):
    if not nodes or len(nodes) < 2:
        return None
    source = rng.choice(nodes)
    target = rng.choice(nodes)
    if source == target:
        return {'source': source, 'target': target}
    return {'source': source, 'target': target}

def check(adj, nodes, edge_list, params, answer):
    source = params['source']
    target = params['target']
    if not answer:
        # Check if no path exists
        visited = set()
        queue = deque([source])
        visited.add(source)
        while queue:
            node = queue.popleft()
            for neighbor in adj[node]:
                if neighbor not in visited:
                    visited.add(neighbor)
                    queue.append(neighbor)
        if target in visited:
            return (False, "Path exists but answer is empty")
        return (True, "No path exists")
    
    # Check path validity
    if answer[0] != source or answer[-1] != target:
        return (False, "Path does not start/end correctly")
    for i in range(len(answer)-1):
        u, v = answer[i], answer[i+1]
        if v not in adj[u]:
            return (False, f"Edge {u}-{v} not in graph")
    
    # Check if it's shortest
    visited = set()
    queue = deque([source])
    visited.add(source)
    dist = {source: 0}
    while queue:
        node = queue.popleft()
        for neighbor in adj[node]:
            if neighbor not in visited:
                visited.add(neighbor)
                dist[neighbor] = dist[node] + 1
                queue.append(neighbor)
    if len(answer) - 1 != dist.get(target, float('inf')):
        return (False, "Not shortest path")
    return (True, "Valid shortest path")
