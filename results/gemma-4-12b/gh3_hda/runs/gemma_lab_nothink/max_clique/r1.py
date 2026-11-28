import time

def solve(adj, nodes, edge_list, params):
    start_time = time.time()
    time_limit = 25.0
    
    # Convert adjacency list to sets for O(1) lookup
    adj_sets = {u: set(neighbors) for u, neighbors in adj.items()}
    
    max_clique = []

    def bron_kerbosch_pivot(r, p, x):
        nonlocal max_clique
        
        # If no more nodes can be added to the clique
        if not p and not x:
            if len(r) > len(max_clique):
                max_clique = list(r)
            return

        if not p:
            return

        # Time check
        if time.time() - start_time > time_limit:
            return

        # Pruning: if current clique + remaining candidates <= max_clique, skip
        if len(r) + len(p) <= len(max_clique):
            return

        # Choose pivot: node in P U X with max neighbors in P
        pivot_candidates = p | x
        pivot = max(pivot_candidates, key=lambda u: len(adj_sets[u] & p))
        
        # Nodes to explore: P \ neighbors(pivot)
        remaining_p = p - adj_sets[pivot]
        
        # Sort remaining_p by degree in P to improve pruning
        sorted_p = sorted(list(remaining_p), key=lambda u: len(adj_sets[u] & p), reverse=True)
        
        for v in sorted_p:
            bron_kerbosch_pivot(
                r | {v},
                p & adj_sets[v],
                x & adj_sets[v]
            )
            p.remove(v)
            x.add(v)

    # Optimization: Degeneracy ordering
    # This helps process nodes in an order that limits the branching factor
    degrees = {u: len(adj_sets[u]) for u in nodes}
    remaining_nodes = set(nodes)
    ordering = []
    
    # Simple greedy ordering: nodes with smaller degrees first
    # Actually, for Max Clique, processing high degree nodes first often helps find a large clique early
    sorted_nodes = sorted(nodes, key=lambda u: len(adj_sets[u]), reverse=True)
    
    # To avoid deep recursion, we use an iterative approach or a carefully managed recursive one.
    # Given the 2000 node limit, we use the recursive BK with a manual stack if needed,
    # but BK with pivoting is usually very fast.
    
    # We can also use a simpler heuristic: find a large clique quickly to prune the search.
    # Greedy clique:
    current_greedy = []
    sorted_by_deg = sorted(nodes, key=lambda u: len(adj_sets[u]), reverse=True)
    for u in sorted_by_deg:
        if all(u in adj_sets[v] for v in current_greedy):
            current_greedy.append(u)
    max_clique = list(current_greedy)

    # Run BK
    # To handle the recursion limit, we use a manual stack for the BK algorithm
    # Stack stores (r, p, x)
    stack = [(set(), set(nodes), set())]
    
    # However, the pivot logic is hard to do iteratively without complexity.
    # Let's use the recursive one but increase the limit.
    import sys
    sys.setrecursionlimit(5000)
    
    # Re-run BK with the initial max_clique from greedy
    bron_kerbosch_pivot(set(), set(nodes), set())
    
    return max_clique
