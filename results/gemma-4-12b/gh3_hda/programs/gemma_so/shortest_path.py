from collections import deque

def solve(adj, nodes, edge_list, params):
    source = params['source']
    target = params['target']
    
    if source == target:
        return [source]
    
    # BFS to find the shortest path
    queue = deque([source])
    # parent dictionary stores the node that preceded the current node in the shortest path
    parent = {source: None}
    
    while queue:
        u = queue.popleft()
        
        if u == target:
            # Reconstruct path
            path = []
            curr = target
            while curr is not None:
                path.append(curr)
                curr = parent[curr]
            return path[::-1]
        
        # Get neighbors of u. adj is a dict node -> list of neighbors.
        # Using .get(u, []) to handle nodes with no edges.
        neighbors = adj.get(u, [])
        for v in neighbors:
            if v not in parent:
                parent[v] = u
                queue.append(v)
                
    return []

def make_params(rng, adj, nodes, edge_list):
    import random
    # Any source and target from nodes is valid.
    source = rng.choice(nodes)
    target = rng.choice(nodes)
    return {'source': source, 'target': target}

def check(adj, nodes, edge_list, params, answer):
    source = params['source']
    target = params['target']
    
    # If answer is empty, check if a path actually exists
    if not answer:
        queue = deque([source])
        visited = {source}
        found = False
        while queue:
            u = queue.popleft()
            if u == target:
                found = True
                break
            for v in adj.get(u, []):
                if v not in visited:
                    visited.add(v)
                    queue.append(v)
        if found:
            return False, "Path exists but answer is empty"
        return True, "No path exists and answer is empty"
    
    # If answer is not empty, check its validity
    if answer[0] != source or answer[-1] != target:
        return False, "Path does not start at source or end at target"
    
    for i in range(len(answer) - 1):
        u, v = answer[i], answer[i+1]
        if v not in adj.get(u, []):
            return False, f"Edge ({u}, {v}) does not exist"
            
    # Check optimality using BFS
    queue = deque([(source, 0)])
    visited = {source: 0}
    min_dist = float('inf')
    while queue:
        u, d = queue.popleft()
        if u == target:
            min_dist = d
            break
        for v in adj.get(u, []):
            if v not in visited:
                visited[v] = d + 1
                queue.append((v, d + 1))
    
    if len(answer) - 1 != min_dist:
        return False, f"Path length {len(answer)-1} is not optimal (min_dist={min_dist})"
        
    return True, "Correct"
