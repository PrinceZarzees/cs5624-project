def solve(adj, nodes, edge_list, params):
    if not edge_list:
        return []
    best = list(nodes)
    best_size = len(best)
    
    stack = []
    stack.append((edge_list, [], 0))
    
    while stack:
        edges, current, current_size = stack.pop()
        if not edges:
            if current_size < best_size:
                best = list(current)
                best_size = current_size
            continue
        if current_size >= best_size:
            continue
        # Select the edge with the highest degree sum
        selected_edge = None
        max_deg = -1
        for e in edges:
            u, v = e
            deg = len(adj[u]) + len(adj[v])
            if deg > max_deg:
                max_deg = deg
                selected_edge = e
        u, v = selected_edge
        # Option 1: include u
        new_edges1 = [e for e in edges if e[0] != u and e[1] != u]
        stack.append((new_edges1, current + [u], current_size + 1))
        # Option 2: include v
        new_edges2 = [e for e in edges if e[0] != v and e[1] != v]
        stack.append((new_edges2, current + [v], current_size + 1))
    
    return best

def make_params(rng, adj, nodes, edge_list):
    return {}

def check(adj, nodes, edge_list, params, answer):
    # Check validity
    for u, v in edge_list:
        if u not in answer and v not in answer:
            return (False, "Not a valid vertex cover")
    # Check optimality for small graphs
    if len(nodes) > 9:
        return (True, "Skipped exhaustive check for large graph")
    min_size = len(answer)
    for i in range(1, 1 << len(nodes)):
        subset = []
        for j in range(len(nodes)):
            if (i >> j) & 1:
                subset.append(nodes[j])
        valid = True
        for u, v in edge_list:
            if u not in subset and v not in subset:
                valid = False
                break
        if valid and len(subset) < min_size:
            min_size = len(subset)
    return (len(answer) == min_size, f"Expected minimum size {min_size}, got {len(answer)}")
