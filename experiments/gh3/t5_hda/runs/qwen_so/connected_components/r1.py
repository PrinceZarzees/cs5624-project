def solve(adj, nodes, edge_list, params):
    visited = set()
    result = []
    for node in nodes:
        if node not in visited:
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
    visited = set()
    components = []
    for node in nodes:
        if node not in visited:
            queue = [node]
            visited.add(node)
            component = [node]
            while queue:
                current = queue.pop(0)
                for neighbor in adj[current]:
                    if neighbor not in visited:
                        visited.add(neighbor)
                        component.append(neighbor)
                        queue.append(neighbor)
            components.append(component)
    if len(answer) != len(components):
        return (False, "wrong number of components")
    for node in answer:
        if node not in nodes:
            return (False, "node not in nodes list")
    component_sets = [set(c) for c in components]
    for comp in component_sets:
        count = 0
        for node in answer:
            if node in comp:
                count += 1
        if count != 1:
            return (False, "component has wrong number of answer nodes")
    return (True, "correct")
