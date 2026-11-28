from collections import deque

def solve(adj, nodes, edge_list, params):
    """
    Finds the diameter of a connected graph and returns a shortest path
    between two nodes that are at the diameter distance.
    """
    n = len(nodes)
    if n == 0:
        if n == 1:
            return [nodes[0]]]
        
        # Map each node ID to an index 0..n-1 for faster array access
        node_to_idx = {node: i for i, node in enumerate(nodes))}
        # Build an adjacency list using indices
        adj_idx = [[] for _ in range(n))]
        for u in nodes:
            u_idx = node_to_idx[u]
            for v in adj[u]]:
                v_idx = node_to_idx[v]
                adj_idx[u_idx].append(v_idx)
        
        max_dist = -1
        best_pair = (-1, -1)
        
        # Run a BFS from every node to find the maximum shortest-path distance
        for i in range(n)):
            dist = [-1] * n
            dist[i] = 0
            queue = [i]
            # Standard BFS using a list as a queue (faster in Python)
            for u in queue:
                d_u = dist[u]
                if d_u > max_dist:
                    max_dist = d_u
                    best_pair = (i, u)
                
                # Optimization: local variable for neighbors
                neighbors = adj_idx[u]
                for v in neighbors:
                    if dist[v] == -1:
                        dist[v] = d_u + 1
                        queue.append(v)
        
        # If no pair was found (should not happen for connected graphs), return []
        if best_pair == (-1, -1):
            return []
        
        start_idx, end_idx = best_pair
        
        # Rerun BFS from the start node of the best pair to reconstruct the path
        dist = [-1] * n
        parent = [-1] * n
        dist[start_idx] = 0
        queue = [start_idx]
        for u in queue:
            d_u = dist[u]
            neighbors = adj_idx[u]
            for v in neighbors:
                if dist[v] == -1:
                    dist[v] = d_u + 1
                    parent[v] = u
                    queue.append(v)
                    
        # Reconstruct the shortest path from end_idx to start_idx
        path = []
        curr = end_idx
        while curr != -1:
            path.append(nodes[curr])
            curr = parent[curr]
        return path[::-1]
    else:
        return []

def make_params(rng, adj, nodes, edge_list):
    # This is a placeholder as the problem statement says params is an empty dict.
    return {}

def check(adj, nodes, edge_list, params, answer):
    # Brute force all-pairs shortest paths to verify the diameter.
    n = len(nodes)
    if n == 0:
        if n == 1:
            return (answer == [nodes[0]]], "Incorrect path for single node")
        
        node_to_idx = {node: i for i, node in enumerate(nodes))}
        dist_matrix = [[float('inf')] * n for _ in range(n)])
        for i in range(n):
            dist_matrix[i][i] = 0
        for u, v in edge_list:
            u_idx = node_to_idx[u]
            v_idx = node_to_idx[v]
            dist_matrix[u_idx][v_idx] = 1
            dist_matrix[v_idx][u_idx] = 1
            
        # Floyd-Warshall for APSP
        for k in range(n):
            for i in range(n):
                for j in range(n):
                    if dist_matrix[i][j] > dist_matrix[i][k] + dist_matrix[k][j]:
                        dist_matrix[i][j] = dist_matrix[i][k] + dist_matrix[k][j]
        
        max_d = 0
        for i in range(n):
            for j in range(n):
                if dist_matrix[i][j] > max_d:
                    max_d = dist_matrix[i][j]
        
        # Verify the path given by solve
        if not answer:
            return (False, "Empty answer")
        
        # Check if the path is valid
        path_nodes = []
        for i in range(len(answer)):
            if answer[i] not in node_to_idx:
                return (False, "Node in path not in graph")
            path_nodes.append(node_to_idx[answer[i]])
            
        # Check if path is a shortest path between its endpoints
        u_idx = path_nodes[0]
        v_idx = path_nodes[-1]
        if dist_matrix[u_idx][v_idx] != len(path_nodes) - 1:
            return (False, "Path is not a shortest path")
        
        # Check if the distance is the diameter
        if len(path_nodes) - 1 != max_d:
            return (False, f"Path length {len(path_nodes)-1} is not the diameter {max_d}")
            
        return (True, "")
    return (False, "Empty nodes")
