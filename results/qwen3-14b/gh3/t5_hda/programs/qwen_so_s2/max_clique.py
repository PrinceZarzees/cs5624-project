def solve(adj, nodes, edge_list, params):
    import sys
    sys.setrecursionlimit(1000000)
    
    def bron_kerbosch(R, P, X):
        nonlocal max_clique
        if not P and len(R) > len(max_clique):
            max_clique = list(R)
        for v in list(P):
            if not X or v not in X:
                new_P = P & set(adj[v])
                new_X = X | {v}
                bron_kerbosch(R | {v}, new_P, new_X)
    
    max_clique = []
    P = set(nodes)
    bron_kerbosch(set(), P, set())
    return max_clique

def make_params(rng, adj, nodes, edge_list):
    return {}

def check(adj, nodes, edge_list, params, answer):
    from itertools import combinations
    
    def is_clique(clique):
        for u, v in combinations(clique, 2):
            if v not in adj[u]:
                return False
        return True
    
    max_size = 0
    for size in range(len(nodes), 0, -1):
        for clique in combinations(nodes, size):
            if is_clique(clique):
                max_size = size
                break
        if max_size == size:
            break
    if not is_clique(answer):
        return (False, "Not a clique")
    if len(answer) != max_size:
        return (False, "Not maximum size")
    return (True, "")
