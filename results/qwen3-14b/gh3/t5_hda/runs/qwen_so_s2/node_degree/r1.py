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
    expected = 0
    for u, v in edge_list:
        if u == node or v == node:
            expected += 1
    if answer != expected:
        return (False, f"Expected {expected}, got {answer}")
    return (True, "")
