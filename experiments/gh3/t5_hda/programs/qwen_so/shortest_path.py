from collections import deque

def solve(adj, nodes, edge_list, params):
    source = params['source']
    target = params['target']
    if source == target:
        return [source]
    visited = {source}
    queue = deque([(source, [source])])
    while queue:
        node, path = queue.popleft()
        for neighbor in adj[node]:
            if neighbor not in visited:
                visited.add(neighbor)
                new_path = path + [neighbor]
                if neighbor == target:
                    return new_path
                queue.append((neighbor, new_path))
    return []

def make_params(rng, adj, nodes, edge_list):
    if not nodes:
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
                    if neighbor == target:
                        return (False, "Path exists but answer is empty")
                    queue.append(neighbor)
        return (True, "No path exists")
    # Check path validity
    if answer[0] != source or answer[-1] != target:
        return (False, "Path does not start/end correctly")
    for i in range(len(answer)-1):
        u, v = answer[i], answer[i+1]
        if v not in adj[u]:
            return (False, "Invalid edge in path")
    # Check if it's shortest
    visited = {source}
    queue = deque([(source, [source])])
    while queue:
        node, path = queue.popleft()
        if node == target:
            if len(path) < len(answer):
                return (False, "Longer path found")
            elif len(path) == len(answer):
                return (True, "Valid shortest path")
            break
        for neighbor in adj[node]:
            if neighbor not in visited:
                visited.add(neighbor)
                queue.append((neighbor, path + [neighbor]))
    return (True, "Valid shortest path")
