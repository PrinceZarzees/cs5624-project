def solve(adj, nodes, edge_list, params):
    node1 = params['node1']
    node2 = params['node2']
    neighbors1 = set(adj.get(node1, []))
    neighbors2 = set(adj.get(node2, []))
    common = neighbors1 & neighbors2
    return list(common)

def make_params(rng, adj, nodes, edge_list):
    if not nodes:
        return None
    node1 = rng.choice(nodes)
    node2 = rng.choice(nodes)
    return {'node1': node1, 'node2': node2}

def check(adj, nodes, edge_list, params, answer):
    node1 = params['node1']
    node2 = params['node2']
    correct = []
    for node in nodes:
        if node in adj.get(node1, []) and node in adj.get(node2, []):
            correct.append(node)
    if sorted(answer) == sorted(correct):
        return (True, "correct")
    else:
        return (False, f"expected {correct}, got {answer}")
