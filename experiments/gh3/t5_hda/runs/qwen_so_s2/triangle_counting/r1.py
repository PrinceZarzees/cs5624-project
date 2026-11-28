def solve(adj, nodes, edge_list, params):
    total = 0
    for u, v in edge_list:
        common = set(adj[u]) & set(adj[v])
        total += len(common)
    return total // 3

def make_params(rng, adj, nodes, edge_list):
    return None

def check(adj, nodes, edge_list, params, answer):
    from itertools import combinations
    count = 0
    for trio in combinations(nodes, 3):
        a, b, c = trio
        if (b in adj[a]) and (c in adj[b]) and (a in adj[c]):
            count += 1
    return (count == answer, f"Expected {count} but got {answer}")
