def solve(adj, nodes, edge_list, params):
    target = params['node']
    neighbors = adj[target]
    result = [node for node in nodes if node != target and node not in neighbors]
    result.sort(key=lambda x: str(x))
    return result

def make_params(rng, adj, nodes, edge_list):
    if not nodes:
        return None
    node = rng.choice(nodes)
    return {'node': node}

def check(adj, nodes, edge_list, params, answer):
    target = params['node']
    neighbors = adj.get(target, [])
    correct = []
    for node in nodes:
        if node != target and node not in neighbors:
            correct.append(node)
    correct.sort(key=lambda x: str(x))
    if answer == correct:
        return (True, "Correct")
    else:
        return (False, f"Expected {correct}, got {answer}")
