import random
import sys
import time

def solve(adj, nodes, edge_list, params):
    # Convert to a list of edges for easier processing
    edges = edge_list
    
    # If no edges, return empty list
    if not edges:
        return []
    
    # Try to find a minimum vertex cover using a branch and bound approach
    # with pruning for efficiency
    n = len(nodes)
    node_to_index = {node: i for i, node in enumerate(nodes)}
    index_to_node = {i: node for node, i in node_to_index.items()}
    
    # Convert adjacency list to a list of sets for faster lookups
    adj_sets = [set(adj[node]) for node in nodes]
    
    # Try to find a minimum vertex cover using a branch and bound approach
    # with pruning for efficiency
    min_cover = None
    best_size = float('inf')
    start_time = time.time()
    
    def branch_and_bound(current_cover, index, edges_left):
        nonlocal min_cover, best_size, start_time
        
        # Prune if time exceeds 20 seconds
        if time.time() - start_time > 20:
            return
        
        # If no edges left, we have a valid cover
        if not edges_left:
            if len(current_cover) < best_size:
                min_cover = current_cover.copy()
                best_size = len(current_cover)
            return
        
        # If current cover is already worse than best, prune
        if len(current_cover) >= best_size:
            return
        
        # Try to include the first node in the edge
        u, v = edges_left[0]
        u_idx = node_to_index[u]
        v_idx = node_to_index[v]
        
        # Branch 1: include u in the cover
        current_cover.add(u)
        new_edges = [edge for edge in edges_left[1:] if u not in edge and v not in edge]
        branch_and_bound(current_cover, index + 1, new_edges)
        current_cover.remove(u)
        
        # Branch 2: include v in the cover
        current_cover.add(v)
        new_edges = [edge for edge in edges_left[1:] if u not in edge and v not in edge]
        branch_and_bound(current_cover, index + 1, new_edges)
        current_cover.remove(v)
    
    branch_and_bound(set(), 0, edges)
    
    # Return the minimum vertex cover found
    return list(min_cover) if min_cover is not None else []

def make_params(rng, adj, nodes, edge_list):
    # This task requires no parameters, so return an empty dict
    return {}

def check(adj, nodes, edge_list, params, answer):
    # Check if answer is a valid vertex cover
    if not all(u in answer or v in answer for u, v in edge_list):
        return (False, "Not a valid vertex cover")
    
    # Check if it's minimal by brute force for small graphs
    if len(nodes) > 9:
        return (True, "Skipped minimality check for large graph")
    
    # Generate all subsets of nodes and check if any smaller subset is valid
    for size in range(len(answer)):
        for subset in itertools.combinations(nodes, size):
            if all(u in subset or v in subset for u, v in edge_list):
                return (False, "Not minimal")
    return (True, "Valid and minimal vertex cover")
