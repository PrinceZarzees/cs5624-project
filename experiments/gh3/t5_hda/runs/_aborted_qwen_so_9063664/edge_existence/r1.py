def solve(adj, nodes, edge_list, params):
    node1 = params['node1']
    node2 = params['node2']
    return node2 in adj[node1]

def make_params(rng, adj, nodes, edge_list):
    if len(nodes) < 2:
        return None
    node1 = rng.choice(nodes)
    node2 = rng.choice(nodes)
    while node2 == node1:
        node2 = rng.choice(nodes)
    return {'node1': node1, 'node2': node2}

def check(adj, nodes, edge_list, params, answer):
    node1 = params['node1']
    node2 = params['node2']
    expected = (node1, node2) in edge_list or (node2, node1) in edge_list
    ok = answer == expected
    reason = f"Expected {expected}, got {answer}"
    return (ok, reason)
