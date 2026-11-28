def solve(adj, nodes, edge_list, params):
    return len(adj[params['node']])

def make_params(rng, adj, nodes, edge_list):
    if not nodes:
        return None
    node = rng.choice(nodes)
    return {'node': node}

def check(adj, nodes, edge_list, params, answer):
    target = params['node']
    count = 0
    for u, v in edge_list:
        if u == target or v == target:
            count += 1
    return (count == answer, f"Expected {count}, got {answer}")
