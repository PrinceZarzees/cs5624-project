import collections

def solve(adj, nodes, edge_list, params):
    source = params['source']
    target = params['target']
    
    if source == target:
        return [source]
    
    if source not in adj or target not in adj:
        # Check if source and target are the same node even if not in adj
        if source == target:
            return [source]
        return []

    # BFS to find shortest path
    queue = collections.deque([source])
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
    
    # Reconstruct path
    path = []
    curr = target
    while curr is not None:
        path.append(curr)
        curr = parent[curr]
    
    return path[::-1]

def make_params(rng, adj, nodes, edge_list):
    # This is a helper for the harness, not used by solve.
    # It should return a dict with 'source' and 'target'.
    # Since the harness provides the graph, we just pick two nodes.
    if len(nodes) < 2:
        return None
    u = rng.choice(nodes)
    v = rng.choice(nodes)
    while u == v:
        v = rng.choice(nodes)
    return {'source': u, 'target': v}

def check(adj, nodes, edge_list, params, answer):
    source = params['source']
    target = params['target']
    
    if answer is None:
        return False, "Answer is None"
    
    if not answer:
        # If no path exists, answer must be []
        # Check if a path exists using BFS
        queue = collections.deque([source])
        visited = {source}
        while queue:
            u = queue.popleft()
            if u == target:
                return False, "Path exists but answer is empty"
            for v in adj.get(u, []):
                if v not in visited:
                    visited.add(v)
                    queue.append(v)
        return True, ""

    if answer[0] != source or answer[-1] != target:
        return False, "Path does not start or end correctly"
    
    for i in range(len(answer) - 1):
        u, v = answer[i], answer[i+1]
        if v not in adj.get(u, []):
            return False, f"Edge ({u}, {v}) does not exist"
            
    # Check optimality: BFS distance
    dist = {source: 0}
    queue = collections.deque([source])
    min_dist = float('inf')
    while queue:
        u = queue.popleft()
        if u == target:
            min_dist = min(min_dist, dist[u])
        for v in adj.get(u, []):
            if v not in dist:
                dist[v] = dist[u] + 1
                queue.append(v)
                
    if len(answer) - 1 != min_dist:
        return False, f"Path length {len(answer)-1} is not minimal ({min_dist})"
        
    return True, ""
