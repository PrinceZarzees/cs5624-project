def solve(adj, nodes, edge_list, params):
    count = 0
    node_set = set(nodes)
    for i in range(len(nodes)):
        for j in range(i + 1, len(nodes)):
            if nodes[j] not in adj[nodes[i]]:
                continue
            for k in range(j + 1, len(nodes)):
                u, v, w = nodes[i], nodes[j], nodes[k]
                if v in adj[u] and w in adj[u] and w in adj[v]:
                    count += 1
    return count

def make_params(rng, adj, nodes, edge_list):
    return {}

def check(adj, nodes, edge_list, params, answer):
    count = 0
    node_list = list(nodes)
    for i in range(len(node_list)):
        for j in range(i + 1, len(node_list)):
            if node_list[j] not in adj[node_list[i]]:
                continue
            for k in range(j + 1, len(node_list)):
                u, v, w = node_list[i], node_list[j], node_list[k]
                if v in adj[u] and w in adj[u] and w in adj[v]:
                    count += 1
    return (answer == count, f"Expected {count} triangles, got {answer}")
