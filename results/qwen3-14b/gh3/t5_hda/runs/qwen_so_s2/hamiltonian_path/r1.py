def solve(adj, nodes, edge_list, params):
    n = len(nodes)
    if n == 0:
        return []
    sorted_adj = {}
    for node in adj:
        sorted_adj[node] = sorted(adj[node], key=lambda x: len(adj[x]))
    for start in nodes:
        path = [start]
        visited = set([start])
        stack = [(path, visited)]
        while stack:
            current_path, current_visited = stack.pop()
            if len(current_path) == n:
                return current_path
            current_node = current_path[-1]
            for neighbor in sorted_adj[current_node]:
                if neighbor not in current_visited:
                    new_visited = current_visited.copy()
                    new_visited.add(neighbor)
                    new_path = current_path + [neighbor]
                    stack.append((new_path, new_visited))
    return []

def make_params(rng, adj, nodes, edge_list):
    return {}

def check(adj, nodes, edge_list, params, answer):
    from itertools import permutations
    n = len(nodes)
    if not answer:
        for perm in permutations(nodes):
            valid = True
            for i in range(n-1):
                u, v = perm[i], perm[i+1]
                if v not in adj[u]:
                    valid = False
                    break
            if valid:
                return (False, "expected a Hamiltonian path but answer is empty")
        return (True, "correctly answered empty")
    else:
        if len(answer) != n:
            return (False, "wrong length")
        if set(answer) != set(nodes):
            return (False, "missing nodes")
        for i in range(n-1):
            u, v = answer[i], answer[i+1]
            if v not in adj[u]:
                return (False, "invalid edge")
        has_path = False
        for perm in permutations(nodes):
            valid = True
            for i in range(n-1):
                u, v = perm[i], perm[i+1]
                if v not in adj[u]:
                    valid = False
                    break
            if valid:
                has_path = True
                break
        if not has_path:
            return (False, "answer claims path exists but none do")
        return (True, "valid path")
