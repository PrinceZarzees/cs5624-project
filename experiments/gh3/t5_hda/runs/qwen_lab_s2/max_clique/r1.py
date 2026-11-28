def solve(adj, nodes, edge_list, params):
    from itertools import combinations
    
    def max_clique():
        nodes_sorted = sorted(nodes, key=lambda x: len(adj[x]), reverse=True)
        best = []
        
        def bron_kerbosch(R, P, X):
            nonlocal best
            if not P and not X:
                if len(R) > len(best):
                    best = list(R)
                return
            for v in list(P):
                bron_kerbosch(R + [v], P & adj[v], X & adj[v])
                P.remove(v)
                X.add(v)
        
        for node in nodes_sorted:
            bron_kerbosch([node], set(adj[node]), set())
            if len(best) == len(nodes):
                break
        return best
    
    return max_clique()
