def solve(adj, nodes, edge_list, params):
    node = params['node']
    return len(adj[node])

def make_params(rng, adj, nodes, edge_list):
    if not nodes:
        return None
    node = rng.choice(nodes)
    return {'node': node}

def check(adj, nodes, edge_list, params, answer):
    node = params['node']
    expected = len(adj[node])
    if answer == expected:
        return (True, f"Correct degree {answer} for node {node}")
    else:
        return (False, f"Expected degree {expected} for node {node}, got {answer}")
