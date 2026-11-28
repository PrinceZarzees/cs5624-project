def solve(adj, nodes, edge_list, params):
    n = len(nodes)
    if n == 0:
        return []
    node_to_idx = {node: i for i, node in enumerate(nodes)}
    degrees = {node: len(adj[node]) for node in adj}
    
    # Sort neighbors by degree to prioritize nodes with fewer options
    sorted_adj = {}
    for node in adj:
        sorted_neighbors = sorted(adj[node], key=lambda x: degrees[x])
        sorted_adj[node] = [node_to_idx[neighbor] for neighbor in sorted_neighbors]
    
    # Try each node as a starting point
    for start in nodes:
        start_idx = node_to_idx[start]
        visited = 1 << start_idx
        path = [start]
        
        # Use backtracking with pruning
        def backtrack(current_path, current_visited):
            if len(current_path) == n:
                return current_path
            current_node = current_path[-1]
            current_idx = node_to_idx[current_node]
            for neighbor_idx in sorted_adj[current_node]:
                if not (current_visited & (1 << neighbor_idx)):
                    new_visited = current_visited | (1 << neighbor_idx)
                    new_path = current_path + [nodes[neighbor_idx]]
                    result = backtrack(new_path, new_visited)
                    if result is not None:
                        return result
            return None
        
        result = backtrack(path, visited)
        if result is not None:
            return result
    return []

def make_params(rng, adj, nodes, edge_list):
    return {}

def check(adj, nodes, edge_list, params, answer):
    from itertools import permutations
    n = len(nodes)
    if not answer:
        for perm in permutations(nodes):
            valid = True
            for i in range(n-1):
                u, v = perm[i], perm[i+1]
                if v not in adj[u]:
                    valid = False
                    break
            if valid:
                return (False, "expected a Hamiltonian path but answer is empty")
        return (True, "correctly answered empty")
    else:
        if len(answer) != n:
            return (False, "wrong length")
        if set(answer) != set(nodes):
            return (False, "missing nodes")
        for i in range(n-1):
            u, v = answer[i], answer[i+1]
            if v not in adj[u]:
                return (False, "invalid edge")
        has_path = False
        for perm in permutations(nodes):
            valid = True
            for i in range(n-1):
                u, v = perm[i], perm[i+1]
                if v not in adj[u]:
                    valid = False
                    break
            if valid:
                has_path = True
                break
        if not has_path:
            return (False, "answer claims path exists but none do")
        return (True, "valid path")
