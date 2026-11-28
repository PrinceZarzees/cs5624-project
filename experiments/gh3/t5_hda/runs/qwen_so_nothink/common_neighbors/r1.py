def solve(adj, nodes, edge_list, params):
    node1 = params['node1']
    node2 = params['node2']
    neighbors1 = set(adj.get(node1, []))
    neighbors2 = set(adj.get(node2, []))
    common = neighbors1 & neighbors2
    return sorted(common)

def make_params(rng, adj, nodes, edge_list):
    if len(nodes) < 2:
        return None
    node1 = rng.choice(nodes)
    node2 = rng.choice(nodes)
    if node1 == node2:
        return None
    return {'node1': node1, 'node2': node2}

def check(adj, nodes, edge_list, params, answer):
    node1 = params['node1']
    node2 = params['node2']
    expected = set(adj.get(node1, [])) & set(adj.get(node2, []))
    if set(answer) != expected:
        return (False, f"Expected {expected}, got {answer}")
    return (True, "Correct")
