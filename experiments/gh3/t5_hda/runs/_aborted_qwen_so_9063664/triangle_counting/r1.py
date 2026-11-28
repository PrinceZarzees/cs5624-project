def solve(adj, nodes, edge_list, params):
    neighbor_sets = {node: set(adj[node]) for node in nodes}
    total = 0
    for u in nodes:
        neighbors = adj[u]
        for i in range(len(neighbors)):
            for j in range(i + 1, len(neighbors)):
                v = neighbors[i]
                w = neighbors[j]
                if w in neighbor_sets[v]:
                    total += 1
    return total // 3

def make_params(rng, adj, nodes, edge_list):
    return None

def check(adj, nodes, edge_list, params, answer):
    from itertools import combinations
    count = 0
    for a, b, c in combinations(nodes, 3):
        if b in adj[a] and c in adj[a] and c in adj[b]:
            count += 1
    return (answer == count, f"Expected {count}, got {answer}")
