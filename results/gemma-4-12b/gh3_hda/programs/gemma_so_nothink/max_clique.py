import time
import sys
from itertools import combinations

# Increase recursion depth for deep graphs
sys.setrecursionlimit(10000)

def solve(adj, nodes, edge_list, params):
    start_time = time.time()
    time_limit = 28.0
    
    adj_sets = {u: set(neighbors) for u, neighbors in adj.items()}
    
    # Degeneracy ordering: nodes with lower degrees are processed first
    # This helps in pruning the search space for maximum clique.
    nodes_sorted = sorted(nodes, key=lambda x: len(adj[x]))
    
    best_clique = []

    def bron_kerbosch(P, R, X):
        nonlocal best_clique
        
        if not P and not X:
            if len(R) > len(best_clique):
                best_clique = list(R)
            return

        if not P or (len(R) + len(P) <= len(best_clique)):
            return
        
        if time.time() - start_time > time_limit:
            return
            
        # Pivot selection: choose u in P U X that maximizes |P \cap N(u)|
        # This minimizes the number of recursive calls.
        pivot = max(P | X, key=lambda u: len(P & adj_sets[u]))
        
        # Candidates are nodes in P not connected to the pivot
        candidates = list(P - adj_sets[pivot])
        
        for v in candidates:
            bron_kerbosch(
                P & adj_sets[v],
                R | {v},
                X & adj_sets[v]
            )
            P.remove(v)
            X.add(v)

    # To improve performance on large graphs, we can iterate through 
    # nodes and solve for the max clique in the neighborhood of each node.
    # However, Bron-Kerbosch with pivoting is generally very efficient.
    # We use a slightly modified version to handle the ordering.
    
    # Initial call with all nodes
    # To optimize, we can process nodes in a specific order.
    # But Bron-Kerbosch with pivoting is already quite robust.
    bron_kerbosch(set(nodes), set(), set())
    
    return best_clique

def make_params(rng, adj, nodes, edge_list):
    return {}

def check(adj, nodes, edge_list, params, answer):
    # 1. Check if answer is a clique
    for i in range(len(answer)):
        for j in range(i + 1, len(answer)):
            u, v = answer[i], answer[j]
            if v not in adj.get(u, []):
                return False, "Not a clique"
    
    # 2. Check if it is maximum (only for small graphs n <= 9)
    max_size = 0
    for r in range(len(nodes), 0, -1):
        found_r = False
        for combo in combinations(nodes, r):
            is_clique = True
            for i in range(len(combo)):
                for j in range(i + 1, len(combo)):
                    if combo[j] not in adj.get(combo[i], []):
                        is_clique = False
                        break
                if not is_clique: break
            if is_clique:
                max_size = r
                found_r = True
                break
        if found_r:
            break
            
    if len(answer) != max_size:
        return False, f"Not maximum. Found {len(answer)}, max is {max_size}"
    
    return True, "Correct"
