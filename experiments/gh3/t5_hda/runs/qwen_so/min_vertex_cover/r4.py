import itertools

def solve(adj, nodes, edge_list, params):
    n = len(nodes)
    if n == 0:
        return []
    
    # Precompute adjacency sets for quick access
    adj_set = {node: set(neighbors) for node, neighbors in adj.items()}
    
    # Convert edge_list to list of tuples and create reverse mapping
    edges = list(edge_list)
    edge_set = set(edges)
    edge_index = {edge: i for i, edge in enumerate(edges)}
    
    best = None
    
    def backtrack(active_edges, current_cover):
        nonlocal best
        if best is not None and len(current_cover) >= len(best):
            return
        
        # Prune if no edges remain
        if not active_edges:
            if best is None or len(current_cover) < len(best):
                best = list(current_cover)
            return
        
        # Select the edge with the highest degree sum
        max_deg = -1
        selected_edge = None
        for e in active_edges:
            u, v = e
            deg = len(adj_set[u]) + len(adj_set[v])
            if deg > max_deg:
                max_deg = deg
                selected_edge = e
        
        u, v = selected_edge
        
        # Branch 1: select u
        new_active = set(active_edges)
        for e in active_edges:
            if e != selected_edge and e[0] != u and e[1] != u:
                continue
            new_active.discard(e)
        current_cover.append(u)
        backtrack(new_active, current_cover)
        current_cover.pop()
        
        # Branch 2: select v
        new_active = set(active_edges)
        for e in active_edges:
            if e != selected_edge and e[0] != v and e[1] != v:
                continue
            new_active.discard(e)
        current_cover.append(v)
        backtrack(new_active, current_cover)
        current_cover.pop()
    
    # Start with all edges
    backtrack(set(edges), [])
    return best

def make_params(rng, adj, nodes, edge_list):
    return {}

def check(adj, nodes, edge_list, params, answer):
    for u, v in edge_list:
        if u not in answer and v not in answer:
            return (False, "Edge (%s, %s) not covered" % (u, v))
    min_size = len(answer)
    for i in range(1, len(nodes)+1):
        for subset in itertools.combinations(nodes, i):
            valid = True
            for u, v in edge_list:
                if u not in subset and v not in subset:
                    valid = False
                    break
            if valid:
                if i < min_size:
                    min_size = i
                    break
        if i >= min_size:
            break
    if len(answer) == min_size:
        return (True, "Valid and minimal")
    else:
        return (False, "Not minimal")
