def solve(adj, nodes, edge_list, params):
    """
    Finds all connected components of the graph and returns exactly one node 
    from each component.
    
    Args:
        adj: dict node -> list of neighbour nodes.
        nodes: list of all node ids.
        edge_list: list of (u, v) tuples.
        params: dict with task inputs (empty for this task).
        
    Returns:
        list of node ids, one from each connected component.
    """
    visited = set()
    result = []
    
    # Iterate through all nodes to ensure all components are found.
    for node in nodes:
        if node not in visited:
            # This node belongs to a new connected component.
            result.append(node)
            # Use a stack for an iterative DFS to find all nodes in this component.
            stack = [node]
            visited.add(node)
            while stack:
                u = stack.pop()
                # Get neighbors of the current node.
                neighbors = adj.get(u, [])
                for v in neighbors:
                    if v not in visited:
                        visited.add(v)
                        stack.append(v)
                        
    return result

def make_params(rng, adj, nodes, edge_list):
    """
    Returns the params dictionary for the task.
    """
    return {}

def check(adj, nodes, edge_list, params, answer):
    """
    Verifies that the answer contains exactly one node from each connected component.
    """
    visited = set()
    components = []
    
    # Identify all connected components using DFS.
    for node in nodes:
        if node not in visited:
            component = []
            stack = [node]
            visited.add(node)
            while stack:
                u = stack.pop()
                component.append(u)
                for v in adj.get(u, []):
                    if v not in visited:
                        visited.add(v)
                        stack.append(v)
            components.append(set(component))
            
    # The number of nodes in the answer must match the number of components.
    if len(answer) != len(components):
        return False, "Wrong number of components"
    
    # Map each node in the graph to its component index.
    node_to_comp = {}
    for i, comp in enumerate(components):
        for node in comp:
            node_to_comp[node] = i
            
    comp_ids_in_answer = set()
    for node in answer:
        # Each node in the answer must exist in the original graph.
        if node not in node_to_comp:
            return False, "Node in answer not in graph"
        
        cid = node_to_comp[node]
        # Each node in the answer must belong to a different component.
        if cid in comp_ids_in_answer:
            return False, "Two nodes in answer belong to the same component"
        comp_ids_in_answer.add(cid)
            
    # Ensure that every component was represented in the answer.
    if len(comp_ids_in_answer) != len(components):
        return False, "Not all components are represented"
        
    return True, ""
