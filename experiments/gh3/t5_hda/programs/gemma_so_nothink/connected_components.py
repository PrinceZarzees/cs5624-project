import collections

def solve(adj, nodes, edge_list, params):
    """
    Finds all connected components of the graph and returns exactly one node from each.
    """
    visited = set()
    representatives = []
    
    # Use a sorted list of nodes to ensure deterministic behavior
    sorted_nodes = sorted(list(nodes))
    
    for node in sorted_nodes:
        if node not in visited:
            # Found a new component
            representatives.append(node)
            # BFS to mark all nodes in this component as visited
            queue = collections.deque([node])
            visited.add(node)
            while queue:
                u = queue.popleft()
                for v in adj.get(u, []):
                    if v not in visited:
                        visited.add(v)
                        queue.append(v)
                        
    return representatives

def make_params(rng, adj, nodes, edge_list):
    # This is a helper for the harness, not used by solve.
    return {}

def check(adj, nodes, edge_list, params, answer):
    # Brute force check for small graphs (<= 9 nodes)
    visited = set()
    components = []
    
    # Identify all actual components
    sorted_nodes = sorted(list(nodes))
    for node in sorted_nodes:
        if node not in visited:
            comp = set()
            queue = collections.deque([node])
            visited.add(node)
            while queue:
                u = queue.popleft()
                comp.add(u)
                for v in adj.get(u, []):
                    if v not in visited:
                        visited.add(v)
                        queue.append(v)
            components.append(comp)
    
    # Check if the number of representatives matches the number of components
    if len(answer) != len(components):
        return False, "Wrong number of components"
    
    # Check if each node in answer belongs to a unique component
    # and that every component has exactly one representative in answer.
    # We use a list of booleans to track which component has been 'covered'
    covered = [False] * len(components)
    
    for node in answer:
        found_comp = False
        for i in range(len(components)):
            if node in components[i] and not covered[i]:
                covered[i] = True
                found_comp = True
                break
        if not found_comp:
            # Either node is not in any component, or it's in a component 
            # that already has a representative, or it's in a component 
            # but we already marked it as covered.
            # Let's be more precise:
            pass
            
    # Re-verify: every component must have exactly one node from 'answer'
    # and every node in 'answer' must belong to exactly one component.
    
    # Map each node in answer to its component index
    node_to_comp_idx = {}
    for i, comp in enumerate(components):
        for node in comp:
            node_to_comp_idx[node] = i
            
    # Check 1: Every node in answer must exist in the graph
    for node in answer:
        if node not in node_to_comp_idx:
            return False, f"Node {node} does not belong to any component"
            
    # Check 2: Every component must have exactly one representative
    comp_counts = [0] * len(components)
    for node in answer:
        idx = node_to_comp_idx[node]
        comp_counts[idx] += 1
        
    for count in comp_counts:
        if count != 1:
            return False, "Some component has zero or multiple representatives"
            
    return True, "Correct"
