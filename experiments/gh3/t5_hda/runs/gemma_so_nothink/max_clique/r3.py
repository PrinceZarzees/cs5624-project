import time
import sys

# Increase recursion depth for deep graphs, though we use an iterative-like 
# approach or careful recursion for Bron-Kerbosch.
sys.setrecursionlimit(10000)

def solve(adj, nodes, edge_list, params):
    start_time = time.time()
    time_limit = 28.0
    
    adj_sets = {u: set(neighbors) for u, neighbors in adj.items()}
    
    # Degeneracy ordering helps significantly in clique finding
    # Order nodes by degree to process "simpler" parts of the graph first
    nodes_sorted = sorted(nodes, key=lambda x: len(adj[x]))
    
    best_clique = []

    def bron_kerbosch(P, R, X):
        nonlocal best_clique
        
        if not P and not X:
            if len(R) > len(best_clique):
                best_clique = list(R)
            return

        if not P:
            return

        # Pruning: if current R + remaining P cannot beat best_clique
        if len(R) + len(P) <= len(best_clique):
            return
        
        # Time check
        if time.time() - start_time > time_limit:
            return

        # Pivot selection: choose u in P U X that maximizes |P \cap N(u)|
        # This minimizes the number of recursive calls.
        pivot = max(P | X, key=lambda u: len(P & adj_sets[u]))
        
        # Candidates are nodes in P not connected to the pivot
        candidates = list(P - adj_sets[pivot]))
        
        # To optimize, we process candidates in a specific order
        # but for simplicity, we iterate through the set difference.
        for v in candidates:
            bron_kerbosch(
                P & adj_sets[v],
                R | {v},
                X & adj_sets[v]
            )
            P.remove(v)
            X.add(v)

    # Optimization: Bron-Kerbosch is often faster if we process 
    # nodes in a degeneracy ordering or simply a good heuristic order.
    # However, for Max Clique, we can also use a simpler approach:
    # Iterate through nodes and find max clique in the subgraph of neighbors.
    
    # Let's use a slightly more robust version of Bron-Kerbosch
    # with a simple ordering.
    
    # Re-defining the recursive call to be more efficient with sets
    def solve_recursive(P, R, X):
        nonlocal best_clique
        if not P and not X:
            if len(R) > len(best_clique):
                best_clique = list(R)
            return
        
        if not P or (len(R) + len(P) <= len(best_clique)):
            return
        
        if time.time() - start_time > time_limit:
            return
            
        u = max(P | X, key=lambda node: len(P & adj_sets[node]))
        
        for v in list(P - adj_sets[u])):
            solve_recursive(P & adj_sets[v], R | {v}, X & adj_sets[v])
            P.remove(v)
            X.add(v)

    # Initial call
    solve_recursive(set(nodes), set(), set())
    
    return best_clique

def make_params(rng, adj, nodes, edge_list):
    return {}

def check(adj, nodes, edge_list, params, answer):
    # Brute force check for small graphs (n <= 9)
    # 1. Check if answer is a clique
    for i in range(len(answer)):
        for j in range(i + 1, len(answer)):
            u, v = answer[i], answer[j]
            if v not in adj.get(u, []):
                return False, "Not a clique"
    
    # 2. Check if it is maximum
    # Since n <= 9, we can find the max clique size easily
    max_size = 0
    from itertools import combinations
    for r in range(len(nodes), 0, -1):
        for combo in combinations(nodes, r):
            is_clique = True
            for i in range(len(combo)):
                for j in range(i + 1, len(combo)):
                    if combo[j] not in adj.get(combo[i], []):
                        is_clique = False
                        break
                if not is_clique: break
            if is_clique:
                if r > max_size:
                    max_size = r
                break
        if max_size > 0:
            break
            
    if len(answer) != max_size:
        return False, f"Not maximum. Found {len(answer)}, max is {max_size}"
    
    return True, "Correct"
