import collections
import time

def solve(adj, nodes, edge_list, params):
    num_nodes = len(nodes)
    if num_nodes == 0:
        return []
    if num_nodes == 1:
        return [nodes[0]]
    
    node_to_idx = {node: i for i, node in enumerate(nodes)}
    adj_idx = [[] for _ in range(num_nodes))]
    for u in adj:
        u_idx = node_to_idx[u]
        for v in adj[u]]:
            adj_idx[u_idx].append(node_to_idx[v]))
            
    max_dist = -1
    best_pair = (0, 0)
    
    start_time = time.time()
    
    for i in range(num_nodes)):
        if time.time() - start_time > 25:
            break
            
        dist = [-1] * num_nodes
        dist[i] = 0
        queue = [i]
        q_ptr = 0
        
        while q_ptr < len(queue)):
            u = queue[q_ptr]
            q_ptr += 1
            d_u_plus_1 = dist[u] + 1
            for v in adj_idx[u]]:
                if dist[v] == -1:
                    dist[v] = d_u_plus_1
                    queue.append(v)
                    if dist[v] > max_dist:
                        max_dist = dist[v]
                        best_pair = (i, v)
                        
    # Re-run BFS to find the shortest path for the best_pair
    start_node, end_node = best_pair
    dist = [-1] * num_nodes
    parent = [-1] * num_nodes
    dist[start_node] = 0
    queue = [start_node]
    q_ptr = 0
    while q_ptr < len(queue)):
        u = queue[q_ptr]
        q_ptr += 1
        d_u_plus_1 = dist[u] + 1
        for v in adj_idx[u]]:
            if dist[v] == -1:
                dist[v] = d_u_plus_1
                parent[v] = u
                queue.append(v)
                if v == end_node:
                    break
            if v == end_node:
                break
        if dist[end_node] != -1:
            break
            
    # Reconstruct path
    path = []
    curr = end_node
    while curr != -1:
        path.append(nodes[curr])
        curr = parent[curr]
     return path[::-1]
