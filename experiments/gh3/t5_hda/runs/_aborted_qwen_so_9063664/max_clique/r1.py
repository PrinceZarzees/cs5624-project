def solve(adj, nodes, edge_list, params):
    if not nodes:
        return []
    
    # Precompute adjacency sets for O(1) lookups
    adj_set = {n: set(adj[n]) for n in nodes}
    
    max_clique = []
    
    def is_clique(clique):
        for i in range(len(clique)):
            for j in range(i+1, len(clique)):
                if clique[j] not in adj_set[clique[i]]:
                    return False
        return True
    
    def dfs(current, candidates):
        nonlocal max_clique
        if len(current) > len(max_clique):
            max_clique = list(current)
        if not candidates:
            return
        # Sort candidates by degree descending for better pruning
        candidates = sorted(candidates, key=lambda x: len(adj_set[x]), reverse=True)
        for i, node in enumerate(candidates):
            # Prune if current + node can't beat current max
            if len(current) + len(candidates) - i <= len(max_clique):
                continue
            # Check if node is connected to all in current
            if all(node in adj_set[n] for n in current):
                new_candidates = [n for n in candidates[i+1:] if n in adj_set[node] and n in adj_set[n]]
                dfs(current + [node], new_candidates)
    
    # Start DFS from each node
    for node in nodes:
        initial_candidates = [n for n in nodes if n in adj_set[node] and n != node]
        dfs([node], initial_candidates)
    
    return max_clique

def make_params(rng, adj, nodes, edge_list):
    return {}

def check(adj, nodes, edge_list, params, answer):
    if not answer:
        return (len(nodes) == 0, "empty answer for empty graph")
    
    # Check if answer is a valid clique
    for i in range(len(answer)):
        for j in range(i+1, len(answer)):
            if answer[j] not in adj[answer[i]]:
                return (False, f"pair {answer[i]}-{answer[j]} not connected")
    
    # Check if it's maximum by brute force
    max_size = 0
    for size in range(len(nodes), 0, -1):
        from itertools import combinations
        for subset in combinations(nodes, size):
            valid = True
            for i in range(len(subset)):
                for j in range(i+1, len(subset)):
                    if subset[j] not in adj[subset[i]]:
                        valid = False
                        break
                if not valid:
                    break
            if valid:
                max_size = size
                break
        if max_size == size:
            break
    
    return (len(answer) == max_size, f"not maximum clique (found size {max_size}, got {len(answer)})")
