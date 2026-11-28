from collections import deque

def solve(adj, nodes, edge_list, params):
    """
    Finds the diameter of a connected graph and returns the path of nodes
    representing that diameter.
    """
    n = len(nodes)
    if n == 0:
        return []
    if n == 1:
        return [nodes[0]]]
    
    # Map nodes to indices 0..n-1
    node_to_idx = {node: i for i, node in enumerate(nodes)}
    idx_to_node = {i: node for i, node in enumerate(nodes)}
    
    # Build adjacency list using indices
    adj_idx = [[] for _ in range(n)]
    for u in adj:
        u_idx = node_to_idx[u]
        for v in adj[u]]:
            adj_idx[u_idx].append(node_to_idx[v]))
            
    # Optimization: If the graph is a tree, we can use the 2-BFS trick.
    # A connected graph is a tree if it has n-1 edges.
    if len(edge_list) == n - 1:
        # Tree case: Two BFS passes are enough to find the diameter.
        def bfs_tree(start_idx):
            dist = [-1] * n
            parent = [-1] * n
            dist[start_idx] = 0
            queue = deque([start_idx]))
            farthest_node = start_idx
            while queue:
                curr = queue.popleft()
                if dist[curr] > dist[farthest_node]]:
                    farthest_node = curr
                for neighbor in adj_idx[curr]]:
                    if dist[neighbor] == -1:
                        dist[neighbor] = dist[curr] + 1
                        parent[neighbor] = curr
                        queue.append(neighbor))
            return farthest_node, dist, parent

        # First BFS to find one endpoint of the diameter
        u, _, _ = bfs_tree(0)
        # Second BFS from that endpoint to find the other endpoint
        v, dist_v, parent_v = bfs_tree(u)
        
        # Reconstruct the path from v back to u
        path = []
        curr = v
        while curr != -1:
            path.append(idx_to_node[curr]))
            curr = parent_v[curr])
        return path[::-1]
    else:
        # General graph case: Run BFS from every node to find the maximum shortest path.
        # Complexity is O(V * (V + E)).
        global_max_dist = -1
        best_pair = (0, 0)
        
        # To optimize memory and speed, reuse the dist and visited arrays.
        dist = [-1] * n
        visited = [-1] * n
        token = 0
        
        for start_idx in range(n)):
            token += 1
            dist[start_idx] = 0
            visited[start_idx] = token
            queue = deque([start_idx]))
            
            farthest_node = start_idx
            while queue:
                curr = queue.popleft()
                if dist[curr] > dist[farthest_node]]:
                    farthest_node = curr
                
                d_next = dist[curr] + 1
                for neighbor in adj_idx[curr]]:
                    if visited[neighbor] != token:
                        visited[neighbor] = token
                        dist[neighbor] = d_next
                        queue.append(neighbor))
            
            if dist[farthest_node] > global_max_dist:
                global_max_dist = dist[farthest_node]
                best_pair = (start_idx, farthest_node)
                # Early exit if we find the maximum possible diameter
                if global_max_dist == n - 1:
                    break
        
        # Final BFS to reconstruct the path between the two nodes in best_pair
        u_idx, v_idx = best_pair
        dist_final = [-1] * n
        parent_final = [-1] * n
        dist_final[u_idx] = 0
        queue = deque([u_idx]))
        while queue:
            curr = queue.popleft()
            if curr == v_idx:
                break
            for neighbor in adj_idx[curr]]:
                if dist_final[neighbor] == -1:
                    dist_final[neighbor] = dist_final[curr] + 1
                    parent_final[neighbor] = curr
                    queue.append(neighbor))
        
        path = []
        curr = v_idx
        while curr != -1:
            path.append(idx_to_node[curr]))
            curr = parent_final[curr])
        return path[::-1]
