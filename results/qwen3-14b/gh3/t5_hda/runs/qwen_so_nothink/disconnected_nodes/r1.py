def solve(adj, nodes, edge_list, params):
    target = params['node']
    visited = set()
    stack = [target]
    visited.add(target)
    while stack:
        current = stack.pop()
        for neighbor in adj[current]:
            if neighbor not in visited:
                visited.add(neighbor)
                stack.append(neighbor)
    result = [node for node in nodes if node != target and node not in visited]
    return sorted(result)

def make_params(rng, adj, nodes, edge_list):
    if not nodes:
        return None
    return {'node': rng.choice(nodes)}

def check(adj, nodes, edge_list, params, answer):
    target = params['node']
    visited = set()
    stack = [target]
    visited.add(target)
    while stack:
        current = stack.pop()
        for neighbor in adj[current]:
            if neighbor not in visited:
                visited.add(neighbor)
                stack.append(neighbor)
    expected = [node for node in nodes if node != target and node not in visited]
    expected.sort()
    return (answer == expected, f"Expected {expected}, got {answer}")
