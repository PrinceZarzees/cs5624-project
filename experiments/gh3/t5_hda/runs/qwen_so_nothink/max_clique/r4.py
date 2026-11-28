def solve(adj, nodes, edge_list, params):
    import itertools
    
    def is_clique(candidates):
        for u, v in itertools.combinations(candidates, 2):
            if v not in adj[u]:
                return False
        return True
    
    def max_clique():
        best = []
        # Order nodes by degree descending to improve pruning
        nodes_sorted = sorted(nodes, key=lambda x: len(adj[x]), reverse=True)
        
        def backtrack(start, current):
            nonlocal best
            if len(current) > len(best):
                best = list(current)
            if start >= len(nodes_sorted):
                return
            # Prune: if the current size + remaining nodes can't exceed best, stop
            if len(current) + (len(nodes_sorted) - start) <= len(best):
                return
            # Try adding the current node if it's compatible with the current clique
            node = nodes_sorted[start]
            if all(node in adj[n] for n in current):
                current.append(node)
                backtrack(start + 1, current)
                current.pop()
            # Continue without the current node
            backtrack(start + 1, current)
        
        backtrack(0, [])
        return best
    
    return max_clique()


def make_params(rng, adj, nodes, edge_list):
    return {}


def check(adj, nodes, edge_list, params, answer):
    import itertools
    
    if not answer:
        if not any(len(adj[u]) >= 1 for u in nodes):
            return (True, "empty answer is correct for empty graph")
        return (False, "empty answer is incorrect")
    
    if not all(v in adj[u] for u, v in itertools.combinations(answer, 2)):
        return (False, "answer is not a clique")
    
    max_size = 0
    max_clique = []
    for size in range(len(nodes), 0, -1):
        for subset in itertools.combinations(nodes, size):
            if all(v in adj[u] for u, v in itertools.combinations(subset, 2)):
                if len(subset) > max_size:
                    max_size = len(subset)
                    max_clique = list(subset)
                if len(subset) == len(answer):
                    if set(subset) == set(answer):
                        return (True, "answer is correct")
                    else:
                        return (False, "answer is not maximum")
    return (True, "answer is correct")
