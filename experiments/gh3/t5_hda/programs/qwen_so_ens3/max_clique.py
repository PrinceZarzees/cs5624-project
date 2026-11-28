def solve(adj, nodes, edge_list, params):
    adj_sets = {node: set(neighbors) for node, neighbors in adj.items()}
    max_clique = []

    def backtrack(current_clique, candidates):
        nonlocal max_clique
        if len(current_clique) > len(max_clique):
            max_clique = list(current_clique)
        if not candidates:
            return
        if len(current_clique) + len(candidates) <= len(max_clique):
            return
        sorted_candidates = sorted(candidates, key=lambda x: len(adj_sets[x]), reverse=True)
        for v in sorted_candidates:
            new_candidates = candidates & adj_sets[v]
            backtrack(current_clique + [v], new_candidates)

    initial_candidates = set(nodes)
    backtrack([], initial_candidates)
    return max_clique

def make_params(rng, adj, nodes, edge_list):
    return {}

def check(adj, nodes, edge_list, params, answer):
    import itertools

    for i in range(len(answer)):
        for j in range(i+1, len(answer)):
            u = answer[i]
            v = answer[j]
            if v not in adj[u]:
                return (False, f"pair {u}, {v} not connected")
    max_size = 0
    for size in range(len(nodes), 0, -1):
        for subset in itertools.combinations(nodes, size):
            valid = True
            for i in range(len(subset)):
                for j in range(i+1, len(subset)):
                    u = subset[i]
                    v = subset[j]
                    if v not in adj[u]:
                        valid = False
                        break
                if not valid:
                    break
            if valid:
                max_size = size
                break
        if max_size > 0:
            break
    if len(answer) != max_size:
        return (False, f"not maximum size; found {max_size}, answer has {len(answer)}")
    return (True, "")
