def solve(adj, nodes, edge_list, params):
    node1 = params['node1']
    node2 = params['node2']
    neighbors1 = set(adj[node1])
    neighbors2 = set(adj[node2])
    return list(neighbors1 & neighbors2)

def make_params(rng, adj, nodes, edge_list):
    if len(nodes) < 2:
        return None
    node1 = rng.choice(nodes)
    candidates = [n for n in nodes if n != node1]
    if not candidates:
        return None
    node2 = rng.choice(candidates)
    return {'node1': node1, 'node2': node2}

def check(adj, nodes, edge_list, params, answer):
    node1 = params['node1']
    node2 = params['node2']
    correct = []
    for node in nodes:
        if node in adj[node1] and node in adj[node2]:
            correct.append(node)
    return (sorted(answer) == sorted(correct), "answer must match correct list")
