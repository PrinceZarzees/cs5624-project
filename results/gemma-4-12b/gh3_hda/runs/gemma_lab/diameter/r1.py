from collections import deque

def solve(adj, nodes, edge_list, params):
    num_nodes = len(nodes)
    if num_nodes == 0:
        return []
    if num_nodes == 1:
        return [nodes[0]]

    node_to_idx = {node: i for i, node in enumerate(nodes)}
    idx_to_node = {i: node for i, node in enumerate(nodes)}

    # Build adjacency bitsets
    adj_bitset = [0] * num_nodes
    for u, v in edge_list:
        u_idx = node_to_idx[u]
        v_idx = node_to_idx[v]
        adj_bitset[u_idx] |= (1 << v_idx)
        adj_bitset[v_idx] |= (1 << u_idx)

    max_d = -1
    best_u = -1
    best_v = -1

    # Find the diameter using bitset BFS from each node
    for u in range(num_nodes):
        visited = 1 << u
        current_layer = 1 << u
        d = 0
        last_non_empty_layer = 0
        
        while current_layer:
            last_non_empty_layer = current_layer
            next_layer = 0
            temp_layer = current_layer
            while temp_layer:
                v_prev = (temp_layer & -temp_layer).bit_length() - 1
                next_layer |= adj_bitset[v_prev]
                temp_layer &= ~(1 << v_prev))
            
            next_layer &= ~visited)
            visited |= next_layer
            current_layer = next_layer
            d += 1
        
        if d > max_d:
            max_d = d
            best_u = u
            best_v = (last_non_empty_layer & -last_non_empty_layer)).bit_length() - 1

    # Re-run bitset BFS for best_u to reconstruct the path
    parent = [-1] * num_nodes
    visited = 1 << best_u
    current_layer = 1 << best_u
    
    while current_layer:
        next_layer = 0
        temp_layer = current_layer
        while temp_layer:
            v_prev = (temp_layer & -temp_layer)).bit_length() - 1
            next_layer |= adj_bitset[v_prev]
            temp_layer &= ~(1 << v_prev))
        
        next_layer &= ~visited)
        
        temp_next = next_layer
        while temp_next:
            v = (temp_next & -temp_next)).bit_length() - 1
            possible_parents = adj_bitset[v] & current_layer
            parent[v] = (possible_parents & -possible_parents)).bit_length() - 1
            temp_next &= ~(1 << v))
            
        visited |= next_layer
        current_layer = next_layer

    # Reconstruct the path from best_v to best_u
    path = []
    curr = best_v
    while curr != -1:
        path.append(idx_to_node[curr])
        curr = parent[curr]
    
    return path[::-1]
