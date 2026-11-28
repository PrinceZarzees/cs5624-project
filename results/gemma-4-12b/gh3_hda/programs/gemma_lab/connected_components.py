from collections import deque

def solve(adj, nodes, edge_list, params):
    """
    Finds all connected components of the graph and returns exactly one node 
    from each component as a list.
    
    Args:
        adj: dict node -> list of neighbour nodes.
        nodes: list of all node ids.
        edge_list: list of (u, v) tuples.
        params: dict with task inputs (empty in this case).
        
    Returns:
        list: A list of node ids, one from each connected component.
    """
    visited = set()
    representatives = []
    
    # Iterate through every node provided in the nodes list.
    for node in nodes:
        # If the node has not been visited yet, it belongs to a new component.
        if node not in visited:
            # Add this node as the representative for the new component.
            representatives.append(node)
            
            # Use a deque to perform an iterative BFS to mark all nodes
            # in the current connected component as visited.
            queue = deque([node])
            visited.add(node)
            
            while queue:
                u = queue.popleft()
                
                # Retrieve neighbors from the adjacency dictionary.
                # Using .get(u, []) ensures we don't crash if a node 
                # with no edges is missing from the dictionary keys.
                neighbors = adj.get(u, [])
                for v in neighbors:
                    if v not in visited:
                        visited.add(v)
                        queue.append(v)
                        
    return representatives
