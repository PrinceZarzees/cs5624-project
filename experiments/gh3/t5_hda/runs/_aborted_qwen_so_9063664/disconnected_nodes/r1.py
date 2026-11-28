def solve(adj, nodes, edge_list, params):
    target = params['node']
    neighbors = set(adj[target])
    result = [node for node in nodes if node != target and node not in neighbors]
    result.sort()
    return result

def make_params(rng, adj, nodes, edge_list):
    if not nodes:
        return None
    node = rng.choice(nodes)
    return {'node': node}

def check(adj, nodes, edge_list, params, answer):
    target = params['node']
    neighbors = set(adj[target])
    expected = [node for node in nodes if node != target and node not in neighbors]
    expected.sort()
    if answer == expected:
        return (True, "correct")
    else:
        return (False, f"expected {expected}, got {answer}")
