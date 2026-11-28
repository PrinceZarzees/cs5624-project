import collections

def solve(adj, nodes, edge_list, params):
    """
    Finds the shortest path from params['source'] to params['target']
    using Breadth-First Search (BFS).
    """
    source = params.get('source')
    target = params.get('target')
    
    # Edge cases: source or target not in graph, or source is target
    if source not in adj or target not in adj:
        # If source and target are the same and exist in nodes, path is [source]
        if source == target and source in nodes:
            return [source]
        return []
    
    if source == target:
        return [source]
    
    # BFS initialization
    # queue stores the current node being explored
    queue = collections.deque([source])
    # parent dictionary stores the predecessor of each node to reconstruct path
    # also serves as the 'visited' set
    parent = {source: None}
    
    found = False
    while queue:
        u = queue.popleft()
        
        if u == target:
            found = True
            break
            
        for v in adj.get(u, []):
            if v not in parent:
                parent[v] = u
                queue.append(v)
                
    if not found:
        return []
    
    # Reconstruct path from target to source
    path = []
    curr = target
    while curr is not None:
        path.append(curr)
        curr = parent[curr]
    
    # Path was built backwards, so reverse it
    return path[::-1]
