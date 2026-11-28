import random
import itertools

def solve(adj, nodes, edge_list, params):
    # Build complement graph adjacency list
    complement_adj = {}
    for u in nodes:
        complement_adj[u] = [v for v in nodes if v != u and v not in adj[u]]
    
    # Find maximum clique in complement graph
    best_clique = []
    
    def backtrack(available, current):
        nonlocal best_clique
        if len(current) > len(best_clique):
            best_clique = current[:]
        if not available:
            return
        # Order by degree in complement graph (descending)
        available_sorted = sorted(available, key=lambda x: len(complement_adj[x]), reverse=True)
        for i, node in enumerate(available_sorted):
            # Prune if current size + remaining nodes can't exceed best
            if len(current) + len(available) <= len(best_clique):
                break
            # Select this node and recurse on intersection of neighbors
            next_available = [v for v in available if v in complement_adj[node]]
            backtrack(next_available, current + [node])
    
    backtrack(nodes, [])
    return best_clique

def make_params(rng, adj, nodes, edge_list):
    # Task has no parameters, return empty dict
    return {}

def check(adj, nodes, edge_list, params, answer):
    # Check if answer is an independent set
    for u in answer:
        for v in adj[u]:
            if v in answer:
                return (False, "Not an independent set")
    # Check if it's maximum
    max_size = 0
    max_set = []
    for size in range(len(nodes), 0, -1):
        found = False
        for subset in itertools.combinations(nodes, size):
            valid = True
            for u in subset:
                for v in adj[u]:
                    if v in subset:
                        valid = False
                        break
                if not valid:
                    break
            if valid:
                max_size = size
                max_set = list(subset)
                found = True
                break
        if found:
            break
    return (answer == max_set, f"Expected size {max_size}, got {len(answer)}")
