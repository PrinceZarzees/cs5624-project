def solve(adj, nodes, edge_list, params):
    import sys
    sys.setrecursionlimit(1000000)
    nodes = list(nodes)
    best = []

    def is_better(current):
        return len(current) > len(best)

    def backtrack(available, current):
        nonlocal best
        if is_better(current):
            best = list(current)
        if not available:
            return
        if len(current) + len(available) <= len(best):
            return
        u = max(available, key=lambda x: degrees[x])
        new_available = available - {u} - adj_sets[u]
        backtrack(new_available, current + [u])
        new_available2 = available - {u}
        backtrack(new_available2, current)

    degrees = {u: len(adj[u]) for u in nodes}
    adj_sets = {u: set(neighbors) for u, neighbors in adj.items()}
    backtrack(set(nodes), [])
    return best

def make_params(rng, adj, nodes, edge_list):
    return {}

def check(adj, nodes, edge_list, params, answer):
    from itertools import combinations

    def is_valid(s):
        for u in s:
            for v in adj[u]:
                if v in s:
                    return False
        return True

    if not is_valid(answer):
        return (False, "Answer contains adjacent nodes")
    answer_size = len(answer)
    for r in range(answer_size + 1, len(nodes) + 1):
        for subset in combinations(nodes, r):
            if is_valid(subset):
                return (False, f"Answer is not maximum (found a larger set of size {r})")
    return (True, "")
