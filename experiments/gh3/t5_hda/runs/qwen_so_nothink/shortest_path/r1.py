from collections import deque, defaultdict

def solve(adj, nodes, edge_list, params):
    source = params['source']
    target = params['target']
    
    if source == target:
        return [source]
    
    # BFS to find shortest path
    visited = {source}
    queue = deque([(source, [source])])
    
    while queue:
        node, path = queue.popleft()
        for neighbor in adj[node]:
            if neighbor == target:
                return path + [neighbor]
            if neighbor not in visited:
                visited.add(neighbor)
                queue.append((neighbor, path + [neighbor]))
    
    return []

def make_params(rng, adj, nodes, edge_list):
    if len(nodes) < 2:
        return None
    source = rng.choice(nodes)
    target = rng.choice(nodes)
    if source == target:
        return {'source': source, 'target': target}
    return {'source': source, 'target': target}

def check(adj, nodes, edge_list, params, answer):
    source = params['source']
    target = params['target']
    
    if source == target:
        return (answer == [source], "source and target must be the same")
    
    if not answer:
        return (False, "no path found when one exists")
    
    if answer[0] != source or answer[-1] != target:
        return (False, "path does not start at source or end at target")
    
    # Check if path is valid
    for i in range(len(answer) - 1):
        u, v = answer[i], answer[i+1]
        if v not in adj[u]:
            return (False, "invalid edge in path")
    
    # Check if it's the shortest path
    visited = {source}
    queue = deque([source])
    dist = {source: 0}
    
    while queue:
        node = queue.popleft()
        for neighbor in adj[node]:
            if neighbor not in dist:
                dist[neighbor] = dist[node] + 1
                queue.append(neighbor)
    
    if target not in dist:
        return (False, "no path exists but one was found")
    
    if len(answer) - 1 != dist[target]:
        return (False, "path is not the shortest")
    
    return (True, "correct shortest path")
