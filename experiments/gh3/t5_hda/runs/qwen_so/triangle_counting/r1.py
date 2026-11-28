import itertools

def solve(adj, nodes, edge_list, params):
    adj_set = {u: set(neighbors) for u, neighbors in adj.items()}
    count = 0
    for u in nodes:
        neighbors = adj[u]
        for v, w in itertools.combinations(neighbors, 2):
            if w in adj_set[v]:
                count += 1
    return count // 3

def make_params(rng, adj, nodes, edge_list):
    return {}

def check(adj, nodes, edge_list, params, answer):
    from itertools import combinations
    correct = 0
    for trio in combinations(nodes, 3):
        a, b, c = trio
        if (b in adj[a] and c in adj[a] and c in adj[b]):
            correct += 1
    return (answer == correct, f"Expected {correct}, got {answer}")
