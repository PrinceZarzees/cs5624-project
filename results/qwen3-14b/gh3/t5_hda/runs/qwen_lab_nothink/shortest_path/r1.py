def solve(adj, nodes, edge_list, params):
    from collections import deque
    
    source = params['source']
    target = params['target']
    
    if source == target:
        return [source]
    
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
