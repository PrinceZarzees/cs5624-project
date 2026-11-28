import itertools
from collections import defaultdict

def solve(adj, nodes, edge_list, params):
    n = len(nodes)
    if n == 0:
        return []
    
    edges = list(edge_list)
    m = len(edges)
    if m == 0:
        return []
    
    # Precompute edge degree sum
    edge_degree = [len(adj[u]) + len(adj[v]) for u, v in edges]
    
    # Precompute for each node the list of edges (indices) incident to it
    node_edges = defaultdict(list)
    for idx, (u, v) in enumerate(edges):
        node_edges[u].append(idx)
        node_edges[v].append(idx)
    
    # Sort edges by degree sum descending
    edges_sorted = sorted(range(m), key=lambda i: edge_degree[i], reverse=True)
    
    best = None
    
    def backtrack(active_edges, current_cover):
        nonlocal best
        if best is not None and len(current_cover) >= len(best):
            return
        
        # Find the first active edge in the sorted order
        selected_edge = -1
        for i in edges_sorted:
            if (active_edges & (1 << i)) != 0:
                selected_edge = i
                break
        if selected_edge == -1:
            # No edges left
            if best is None or len(current_cover) < len(best):
                best = list(current_cover)
            return
        
        u, v = edges[selected_edge]
        
        # Branch 1: select u
        new_active = active_edges
        for idx in node_edges[u]:
            new_active &= ~(1 << idx)
        current_cover.append(u)
        backtrack(new_active, current_cover)
        current_cover.pop()
        
        # Branch 2: select v
        new_active = active_edges
        for idx in node_edges[v]:
            new_active &= ~(1 << idx)
        current_cover.append(v)
        backtrack(new_active, current_cover)
        current_cover.pop()
    
    # Initial active_edges has all edges
    initial_active = (1 << m) - 1
    backtrack(initial_active, [])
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
