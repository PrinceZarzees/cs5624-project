def solve(adj, nodes, edge_list, params):
    node1 = params['node1']
    node2 = params['node2']
    common = set(adj[node1]) & set(adj[node2])
    return list(common)

def make_params(rng, adj, nodes, edge_list):
    if len(nodes) < 2:
        return None
    node1 = rng.choice(nodes)
    node2 = rng.choice(nodes)
    return {'node1': node1, 'node2': node2}

def check(adj, nodes, edge_list, params, answer):
    node1 = params['node1']
    node2 = params['node2']
    correct = []
    for node in nodes:
        if node == node1 or node == node2:
            continue
        if node in adj[node1] and node in adj[node2]:
            correct.append(node)
    if not isinstance(answer, list):
        return (False, "answer is not a list")
    if sorted(answer) != sorted(correct):
        return (False, "answer does not match correct list")
    return (True, "correct")
