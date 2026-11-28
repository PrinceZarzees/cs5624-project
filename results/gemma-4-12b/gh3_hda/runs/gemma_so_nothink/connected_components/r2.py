import collections

def solve(adj, nodes, edge_list, params):
    """
    Finds all connected components of the graph and returns exactly one node from each.
    """
    visited = set()
    representatives = []
    
    # Sort nodes to ensure deterministic behavior if needed, 
    # though not required by the problem.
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
    for node in sorted(list(nodes)):
        if node not in visited:
            comp = []
            queue = collections.deque([node])
            visited.add(node)
            while queue:
                u = queue.popleft()
                comp.append(u)
                for v in adj.get(u, []):
                    if v not in visited:
                        visited.add(v)
                        queue.append(v)
            components.append(set(comp))
    
    if len(answer) != len(components):
        return False, "Wrong number of components"
    
    # Check if each node in answer belongs to a unique component
    # and that every component has exactly one representative in answer.
    temp_comps = [s.copy() for s in components]
    for node in answer:
        found = False
        for i in range(len(temp_comps)):
            if node in temp_comps[i]:
                temp_comps[i].remove(node)
                found = True
                break
        if not found:
            return False, f"Node {node} does not belong to any component"
            
    for s in temp_comps:
        if len(s) != 0:
            return False, "Some component has no representative"
            
    return True, "Correct"
