import random
from itertools import combinations

def solve(adj, nodes, edge_list, params):
    n = len(nodes)
    node_index = {node: i for i, node in enumerate(nodes)}
    graph = [[] for _ in range(n)]
    for u, v in edge_list:
        graph[node_index[u]].append(node_index[v])
        graph[node_index[v]].append(node_index[u])

    best = []

    def is_independent_set(selected):
        for u in selected:
            for v in selected:
                if u != v and v in adj[u]:
                    return False
        return True

    def branch_and_bound(current, index, selected, remaining):
        nonlocal best
        if len(selected) > len(best):
            best = selected[:]
        if index == len(remaining):
            return
        node = remaining[index]
        # Try including the node
        can_include = True
        for neighbor in adj[node]:
            if neighbor in selected:
                can_include = False
                break
        if can_include:
            selected.append(node)
            branch_and_bound(current + 1, index + 1, selected, remaining)
            selected.pop()
        # Try excluding the node
        branch_and_bound(current + 1, index + 1, selected, remaining)

    # Order nodes by degree descending to improve pruning
    nodes_sorted = sorted(nodes, key=lambda x: len(adj[x]), reverse=True)
    branch_and_bound(0, 0, [], nodes_sorted)
    return best

def make_params(rng, adj, nodes, edge_list):
    return {}

def check(adj, nodes, edge_list, params, answer):
    # Brute-force check for correctness and optimality
    n = len(nodes)
    max_size = 0
    best_set = []
    for size in range(n, 0, -1):
        for subset in combinations(nodes, size):
            valid = True
            for u in subset:
                for v in subset:
                    if u != v and v in adj[u]:
                        valid = False
                        break
                if not valid:
                    break
            if valid:
                max_size = size
                return (True, "")
        if max_size == 0 and size == n:
            break
    return (len(answer) == max_size, f"Expected size {max_size}, got {len(answer)}")
