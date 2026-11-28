def solve(adj, nodes, edge_list, params):
    # Precompute adjacency sets for faster neighbor lookups
    adj_sets = {node: set(neighbors) for node, neighbors in adj.items()}
    # Sort nodes by degree descending to prioritize more connected nodes
    nodes_sorted = sorted(nodes, key=lambda x: len(adj_sets[x]), reverse=True)
    best_clique = []

    def backtrack(current_clique, candidates):
        nonlocal best_clique
        # Update best_clique if current is larger
        if len(current_clique) > len(best_clique):
            best_clique = current_clique.copy()
        # Prune if the current path cannot yield a better solution
        if len(current_clique) + len(candidates) <= len(best_clique):
            return
        # Generate candidates in the order of sorted nodes
        candidates_sorted = [node for node in nodes_sorted if node in candidates]
        for node in candidates_sorted:
            if not current_clique:
                new_candidates = adj_sets[node]
            else:
                can_add = True
                for v in current_clique:
                    if node not in adj_sets[v]:
                        can_add = False
                        break
                if not can_add:
                    continue
                new_candidates = candidates.intersection(adj_sets[node])
            # Recurse with the new node and updated candidates
            current_clique.append(node)
            backtrack(current_clique, new_candidates)
            current_clique.pop()

    # Start the backtracking with all nodes as possible candidates
    backtrack([], set(nodes_sorted))
    return best_clique
