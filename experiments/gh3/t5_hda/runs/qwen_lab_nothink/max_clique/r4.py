def solve(adj, nodes, edge_list, params):
    import sys
    sys.setrecursionlimit(10000)
    
    def max_clique():
        best = []
        
        def backtrack(current, candidates):
            nonlocal best
            if len(current) > len(best):
                best = list(current)
            if not candidates:
                return
            # Order candidates by degree to improve pruning
            candidates = sorted(candidates, key=lambda x: len(adj[x]), reverse=True)
            for i, node in enumerate(candidates):
                # Check if node is connected to all in current
                if all(node in adj[neighbor] for neighbor in current):
                    new_candidates = [n for n in candidates[i+1:] if n in adj[node]]
                    backtrack(current + [node], new_candidates)
        
        backtrack([], nodes)
        return best
    
    return max_clique()
