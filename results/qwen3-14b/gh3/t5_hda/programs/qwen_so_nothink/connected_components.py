def solve(adj, nodes, edge_list, params):
    visited = set()
    result = []
    for node in nodes:
        if node not in visited:
            # BFS to find connected component
            queue = [node]
            visited.add(node)
            while queue:
                current = queue.pop(0)
                for neighbor in adj[current]:
                    if neighbor not in visited:
                        visited.add(neighbor)
                        queue.append(neighbor)
            result.append(node)
    return result

def make_params(rng, adj, nodes, edge_list):
    return {}

def check(adj, nodes, edge_list, params, answer):
    # Brute-force check: find connected components and verify answer has one node per component
    visited = set()
    components = []
    for node in nodes:
        if node not in visited:
            # BFS to find connected component
            queue = [node]
            visited.add(node)
            component = [node]
            while queue:
                current = queue.pop(0)
                for neighbor in adj[current]:
                    if neighbor not in visited:
                        visited.add(neighbor)
                        queue.append(neighbor)
                        component.append(neighbor)
            components.append(component)
    # Check answer has exactly one node from each component
    if len(answer) != len(components):
        return (False, "Wrong number of nodes in answer")
    component_nodes = set()
    for node in answer:
        found = False
        for comp in components:
            if node in comp:
                if node in component_nodes:
                    return (False, "Duplicate node in answer")
                component_nodes.add(node)
                found = True
                break
        if not found:
            return (False, "Node in answer not in any component")
    return (True, "Correct answer")
