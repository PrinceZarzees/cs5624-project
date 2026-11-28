def solve(adj, nodes, edge_list, params):
    visited = set()
    answer = []
    for node in nodes:
        if node not in visited:
            # BFS to find component
            queue = [node]
            visited.add(node)
            while queue:
                current = queue.pop(0)
                for neighbor in adj[current]:
                    if neighbor not in visited:
                        visited.add(neighbor)
                        queue.append(neighbor)
            answer.append(node)
    return answer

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
                        queue.append(neighbor)
            components.append(component)
    if len(answer) != len(components):
        return (False, "wrong number of components")
    component_sets = [set(c) for c in components]
    answer_nodes = set(answer)
    if len(answer_nodes) != len(answer):
        return (False, "duplicate nodes in answer")
    for node in answer:
        found = False
        for comp in component_sets:
            if node in comp:
                found = True
                break
        if not found:
            return (False, "node in answer not in any component")
    return (True, "correct")
