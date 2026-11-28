import collections

def solve(adj, nodes, edge_list, params):
    """
    Finds the diameter of a connected graph and returns the path between 
    two nodes that are at the maximum shortest-path distance.
    """
    if not nodes:
        return []
    if len(nodes) == 1:
        return [nodes[0]]

    max_dist = -1
    best_path = []

    # To optimize, we can skip some BFS if we find a diameter equal to 
    # the maximum possible (number of nodes - 1), but for 2000 nodes, 
    # O(V*(V+E))) is acceptable in Python if implemented efficiently.
    
    for start_node in nodes:
        # BFS to find distances from start_node
        distances = {node: -1 for node in nodes}
        predecessors = {node: None for node in nodes}
        
        distances[start_node] = 0
        queue = collections.deque([start_node])
        
        local_max_dist = -1
        local_farthest_node = start_node
        
        while queue:
            u = queue.popleft()
            d_u = distances[u]
            
            if d_u > local_max_dist:
                local_max_dist = d_u
                local_farthest_node = u
                
            for v in adj[u]:
                if distances[v] == -1:
                    distances[v] = d_u + 1
                    predecessors[v] = u
                    queue.append(v)
        
        if local_max_dist > max_dist:
            max_dist = local_max_dist
            # Reconstruct path
            path = []
            curr = local_farthest_node
            while curr is not None:
                path.append(curr)
                curr = predecessors[curr]
            best_path = path[::-1]
            
            # Optimization: if diameter is already max possible, we can stop
            if max_dist == len(nodes) - 1:
                break

    return best_path

def make_params(rng, adj, nodes, edge_list):
    # This is a helper for the harness, not used by solve.
    return {}

def check(adj, nodes, edge_list, params, answer):
    # Brute force diameter check for small graphs (<= 9 nodes)
    if not nodes:
        return (True, "")
    if len(nodes) == 1:
        return (answer == [nodes[0]], "Wrong path")
    
    # BFS from every node to find all-pairs shortest paths
    max_d = -1
    best_path_len = 0
    
    for start in nodes:
        dist = {n: -1 for n in nodes}
        pred = {n: None for n in nodes}
        dist[start] = 0
        q = collections.deque([start])
        while q:
            u = q.popleft()
            for v in adj[u]:
                if dist[v] == -1:
                    dist[v] = dist[u] + 1
                    pred[v] = u
                    q.append(v)
        
        for target in nodes:
            if dist[target] > max_d:
                max_d = dist[target]
                # Path reconstruction
                p = []
                curr = target
                while curr is not None:
                    p.append(curr)
                    curr = pred[curr]
                best_path_len = len(p)
                
    if len(answer) != best_path_len:
        return (False, f"Expected path length {best_path_len}, got {len(answer)}")
    
    # Verify path is valid and shortest
    if not answer:
        return (False, "Empty path")
    
    # Check if path is valid
    for i in range(len(answer)-1):
        u, v = answer[i], answer[i+1]
        if v not in adj[u]:
            return (False, "Invalid edge in path")
            
    # Check if path is shortest path between endpoints
    start, end = answer[0], answer[-1]
    # Re-run BFS for these two specific nodes
    dist = {n: -1 for n in nodes}
    dist[start] = 0
    q = collections.deque([start])
    while q:
        u = q.popleft()
        for v in adj[u]:
            if dist[v] == -1:
                dist[v] = dist[u] + 1
                q.append(v)
                
    if dist[end] != len(answer) - 1:
        return (False, "Path is not the shortest path")
        
    return (True, "")
