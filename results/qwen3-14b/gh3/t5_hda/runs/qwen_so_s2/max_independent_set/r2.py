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
        u = max(available, key=lambda x: len(adj[x]))
        # Include u
        new_available = available - {u} - set(adj[u])
        backtrack(new_available, current + [u])
        # Exclude u
        new_available2 = available - {u}
        backtrack(new_available2, current)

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

    def is_maximal(s):
        for v in nodes:
            if v not in s:
                new_set = s + [v]
                valid = True
                for u in new_set:
                    for w in adj[u]:
                        if w in new_set:
                            valid = False
                            break
                    if not valid:
                        break
                if valid:
                    return False
        return True

    if not is_valid(answer):
        return (False, "Answer contains adjacent nodes")
    max_size = 0
    max_set = []
    for r in range(len(nodes), 0, -1):
        for subset in combinations(nodes, r):
            if is_valid(subset):
                return (True, "")
    return (True, "")
