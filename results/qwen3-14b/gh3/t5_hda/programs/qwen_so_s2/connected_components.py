def solve(adj, nodes, edge_list, params):
    visited = set()
    answer = []
    for node in nodes:
        if node not in visited:
            answer.append(node)
            queue = [node]
            visited.add(node)
            while queue:
                current = queue.pop(0)
                for neighbor in adj[current]:
                    if neighbor not in visited:
                        visited.add(neighbor)
                        queue.append(neighbor)
    return answer

def make_params(rng, adj, nodes, edge_list):
    return {}

def check(adj, nodes, edge_list, params, answer):
    visited = set()
    components = []
    for node in nodes:
        if node not in visited:
            component = []
            queue = [node]
            visited.add(node)
            while queue:
                current = queue.pop(0)
                component.append(current)
                for neighbor in adj[current]:
                    if neighbor not in visited:
                        visited.add(neighbor)
                        queue.append(neighbor)
            components.append(component)
    if len(answer) != len(components):
        return (False, f"Expected {len(components)} components, got {len(answer)}")
    answer_set = set(answer)
    for comp in components:
        count = 0
        for node in comp:
            if node in answer_set:
                count += 1
        if count != 1:
            return (False, f"Component {comp} has {count} nodes in answer")
    return (True, "Correct")
