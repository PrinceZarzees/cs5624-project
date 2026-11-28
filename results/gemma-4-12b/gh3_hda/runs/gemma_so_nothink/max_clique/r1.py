import time
import sys

# Increase recursion depth just in case, though we use iterative/efficient structures
sys.setrecursionlimit(5000)

def solve(adj, nodes, edge_list, params):
    """
    Finds a maximum clique in an undirected graph.
    Uses Bron-Kerbosch with pivoting and coloring pruning.
    """
    start_time = time.time()
    time_limit = 28.0
    
    # Convert adj to sets for O(1) lookup
    adj_sets = {u: set(neighbors) for u, neighbors in adj.items()}
    
    best_clique = []

    def get_max_clique(P, R, X):
        nonlocal best_clique
        
        # Time check
        if time.time() - start_time > time_limit:
            return

        if not P and not X:
            if len(R) > len(best_clique):
                best_clique = list(R)
            return

        if not P:
            return

        # Pruning: if current R + remaining P cannot beat best_clique, return
        if len(R) + len(P) <= len(best_clique):
            return

        # Pivot selection: choose u in P U X that maximizes |P \cap N(u)|
        # Actually, any u in P U X works; we pick one with max neighbors in P
        pivot_candidates = P | X
        pivot = max(pivot_candidates, key=lambda u: len(P & adj_sets[u]))
        
        # Bron-Kerbosch with pivoting: only explore nodes in P \ N(pivot)
        remaining_nodes = list(P - adj_sets[pivot])
        
        # Heuristic: sort nodes by degree in the subgraph induced by P
        # This often helps find larger cliques faster
        def degree_in_P(v):
            return len(adj_sets[v] & P)
        
        remaining_nodes.sort(key=degree_in_P, reverse=True)

        for v in remaining_nodes:
            get_max_clique(
                P & adj_sets[v],
                R | {v},
                X & adj_sets[v]
            )
            P.remove(v)
            X.add(v)

    # Initial call
    # To optimize, we can process connected components separately
    visited = set()
    for node in nodes:
        if node not in visited:
            # Find component
            component = set()
            stack = [node]
            visited.add(node)
            while stack:
                curr = stack.pop()
                component.add(curr)
                for neighbor in adj[curr]:
                    if neighbor not in visited:
                        visited.add(neighbor)
                        stack.append(neighbor)
            
            # Solve for this component
            # We use a slightly different approach for components to keep P small
            P_comp = set(component)
            # Re-run BK on this component
            # Note: best_clique is global across components
            # But we need to reset P, R, X for each component call
            # Actually, the recursive function uses nonlocal best_clique, 
            # so it will naturally find the max across all components.
            # However, we need to ensure P, R, X are fresh.
            # Let's just call it once on the whole graph; 
            # BK handles disconnected components naturally.
            pass

    # Actually, BK on the whole graph is fine.
    # Let's refine the BK to be more robust.
    
    # Re-defining the logic slightly to be more efficient
    def solve_recursive(P, R, X):
        nonlocal best_clique
        if not P and not X:
            if len(R) > len(best_clique):
                best_clique = list(R)
            return
        
        if not P: return
        if len(R) + len(P) <= len(best_clique): return
        
        pivot = max(P | X, key=lambda u: len(P & adj_sets[u]))
        
        nodes_to_test = list(P - adj_sets[pivot]))
        # Sort by degree in P
        nodes_to_test.sort(key=lambda v: len(adj_sets[v] & P), reverse=True)
        
        for v in nodes_to_test:
            solve_recursive(P & adj_sets[v], R | {v}, X & adj_sets[v])
            P.remove(v)
            X.add(v)

    # To avoid recursion depth issues, we use a manual stack for BK
    # But BK with pivoting is usually shallow. Let's use the recursive one
    # and ensure it's efficient.
    
    # Optimization: Sort nodes by degree initially
    nodes_sorted = sorted(nodes, key=lambda x: len(adj[x]), reverse=True)
    
    # To handle large graphs, we use a simple greedy coloring bound
    # but for the sake of the solver, standard BK with pivoting is very strong.
    
    solve_recursive(set(nodes), set(), set())
    return best_clique

def make_params(rng, adj, nodes, edge_list):
    return {}

def check(adj, nodes, edge_list, params, answer):
    # Brute force max clique for small graphs (<= 9 nodes)
    n = len(nodes)
    max_clique_size = 0
    best_clique = []
    
    import itertools
    for r in range(n, 0, -1):
        for subset in itertools.combinations(nodes, r):
            is_clique = True
            for u, v in itertools.combinations(subset, 2):
                if v not in adj[u]:
                    is_clique = False
                    break
            if is_clique:
                if r > max_clique_size:
                    max_clique_size = r
                    best_clique = list(subset)
                break
        if max_clique_size > 0:
            break
            
    if len(answer) != max_clique_size:
        return False, "Wrong size"
    
    for u in answer:
        for v in answer:
            if u != v and v not in adj[u]:
                return False, "Not a clique"
    return True, "Correct"
