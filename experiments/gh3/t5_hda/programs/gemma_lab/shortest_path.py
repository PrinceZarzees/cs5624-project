from collections import deque

def solve(adj, nodes, edge_list, params):
    """
    Finds the shortest path from source to target in an undirected graph
    using Breadth-First Search (BFS).
    
    Args:
        adj: dict node -> list of neighbor nodes.
        nodes: list of all node ids.
        edge_list: list of (u, v) tuples.
        params: dict containing 'source' and 'target' node ids.
        
    Returns:
        A list of node ids representing the shortest path from source to target.
        Returns [] if no path exists.
    """
    source = params['source']
    target = params['target']
    
    # If source and target are the same, the path is just the node itself.
    if source == target:
        return [source]
    
    # Standard BFS for finding the shortest path in an unweighted graph.
    # queue stores nodes to visit, parent stores the predecessor of each node
    # to allow for path reconstruction and also serves as the visited set.
    queue = deque([source])
    parent = {source: None}
    
    while queue:
        u = queue.popleft()
        
        # If we reached the target, reconstruct the path.
        if u == target:
            path = []
            curr = target
            while curr is not None:
                path.append(curr)
                curr = parent[curr]
            # The path is built backwards, so we reverse it.
            return path[::-1]
        
        # Explore neighbors of the current node.
        # adj.get(u, []) ensures we don't crash if a node has no neighbors.
        for v in adj.get(u, []):
            if v not in parent:
                parent[v] = u
                queue.append(v)
                
    # If the target was never reached, return an empty list.
    return []
