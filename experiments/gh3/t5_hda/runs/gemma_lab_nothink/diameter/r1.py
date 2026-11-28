import collections

def solve(adj, nodes, edge_list, params):
    """
    Finds the diameter of a connected graph and returns the path 
    representing that diameter.
    """
    if not nodes:
        return []
    
    max_dist = -1
    best_path = []
    
    # Since the graph is connected and we need the diameter, 
    # we must find the max shortest path between any two nodes.
    # For small graphs, BFS from every node is O(V*(V+E)).
    # For 2000 nodes, this might be slow in Python if the graph is dense,
    # but it is the standard way to find the diameter of a general graph.
    
    for start_node in nodes:
        # BFS to find distances from start_node to all other nodes
        distances = {node: -1 for node in nodes}
        parents = {node: None for node in nodes}
        
        distances[start_node] = 0
        queue = collections.deque([start_node])
        
        current_max_dist = -1
        last_node = start_node
        
        while queue:
            u = queue.popleft()
            
            if distances[u] > current_max_dist:
                current_max_dist = distances[u]
                last_node = u
            
            for v in adj[u]:
                if distances[v] == -1:
                    distances[v] = distances[u] + 1
                    parents[v] = u
                    queue.append(v)
        
        if current_max_dist > max_dist:
            max_dist = current_max_dist
            # Reconstruct path
            path = []
            curr = last_node
            while curr is not None:
                path.append(curr)
                curr = parents[curr]
            best_path = path[::-1]
            
    return best_path
