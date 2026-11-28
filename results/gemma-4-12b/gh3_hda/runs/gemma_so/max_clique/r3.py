import time
from itertools import combinations

def solve(adj, nodes, edge_list, params):
    """
    Finds a maximum clique in an undirected simple graph using the MCS algorithm.
    The MCS algorithm uses a degree-based ordering and a pruning bound f[i]
    which represents the maximum clique size in the subgraph induced by nodes_sorted[i:].
    """
    # Convert adjacency lists to sets for O(1) lookup
    adj_sets = {u: set(neighbors) for u, neighbors in adj.items()}
    
    # Order nodes by degree (descending) as a heuristic for the MCS algorithm
    nodes_sorted = sorted(nodes, key=lambda x: len(adj.get(x, [])), reverse=True)
    n = len(nodes_sorted)
    
    # Map each node to its index in the sorted list
    node_to_idx = {node: i for i, node in enumerate(nodes_sorted)}
    
    # f[i] stores the max clique size in the subgraph induced by nodes_sorted[i:]
    f = [0] * (n + 1)
    
    # global_max_clique will store the best clique found so far
    global_max_clique = []
    start_time = time.time()

    def backtrack(candidates, current_clique, local_max_clique):
        nonlocal global_max_clique
        
        # Base case: no more candidates to add
        if not candidates:
            if len(current_clique) > len(local_max_clique[0]):
                local_max_clique[0] = list(current_clique)
            if len(current_clique) > len(global_max_clique):
                global_max_clique[:] = list(current_clique)
            return
        
        # Iterate through candidates
        for j in range(len(candidates)):
            # Time limit check
            if time.time() - start_time > 28:
                return
            
            # Pruning: if current clique + max possible clique from remaining candidates 
            # is not larger than the best found so far, we can stop this branch.
            # Since candidates is sorted by index, candidates[j] is the node with 
            # the smallest index in the remaining candidates.
            if len(current_clique) + f[node_to_idx[candidates[j]]]] <= len(global_max_clique):
                break
            
            u = candidates[j]
            # Only include nodes that are neighbors of u and appear later in the sorted list
            new_candidates = [w for w in candidates[j+1:] if w in adj_sets.get(u, set())]
            backtrack(new_candidates, current_clique + [u], local_max_clique)

    # Compute f[i] values backwards from n-1 down to 0
    for i in range(n - 1, -1, -1):
        v = nodes_sorted[i]
        # Candidates for a clique containing v are neighbors of v that appear later in the ordering
        candidates = [u for u in nodes_sorted[i+1:] if u in adj_sets.get(v, set())]
        
        # Track the best clique found specifically for the subgraph starting at index i
        local_max_clique = [[]]
        backtrack(candidates, [v], local_max_clique)
        
        # f[i] is the max of the best clique found in the subgraph {v_{i+1}...v_{n-1}}
        # and the best clique found that actually includes v_i.
        f[i] = max(f[i+1], len(local_max_clique[0]))
            
    return global_max_clique

def make_params(rng, adj, nodes, edge_list):
    """
    Returns valid task inputs for the given graph.
    """
    return {}

def check(adj, nodes, edge_list, params, answer):
    """
    Verifies if the given answer is a maximum clique using brute force.
    Only called on graphs with at most 9 nodes.
    """
    # Check if the answer is a valid clique
    for u in answer:
        for v in answer:
            if u != v:
                if v not in adj.get(u, []):
                    return False, "Not a clique"
    
    # Find the actual maximum clique size using brute force
    max_size = 0
    for r in range(len(nodes), 0, -1):
        for subset in combinations(nodes, r):
            is_clique = True
            for u in subset:
                for v in subset:
                    if u != v and v not in adj.get(u, []):
                        is_clique = False
                        break
                if not is_clique: break
            if is_clique:
                max_size = r
                break
        if max_size > 0:
            break
            
    if len(answer) != max_size:
        return False, "Not maximum"
    return True, "Ok"
