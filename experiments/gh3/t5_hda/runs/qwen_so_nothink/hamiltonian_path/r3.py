def solve(adj, nodes, edge_list, params):
    n = len(nodes)
    if n == 0:
        return []

    # Try backtracking for small graphs (n <= 9)
    if n <= 9:
        visited = {node: False for node in nodes}
        path = []

        def backtrack(node):
            visited[node] = True
            path.append(node)
            if len(path) == n:
                return True
            for neighbor in adj[node]:
                if not visited[neighbor]:
                    if backtrack(neighbor):
                        return True
            path.pop()
            visited[node] = False
            return False

        for start in nodes:
            if backtrack(start):
                return path
        return []

    # For larger graphs, use iterative backtracking with pruning
    visited = {node: False for node in nodes}
    path = []

    def backtrack(node):
        visited[node] = True
        path.append(node)
        if len(path) == n:
            return True
        for neighbor in adj[node]:
            if not visited[neighbor]:
                if backtrack(neighbor):
                    return True
        path.pop()
        visited[node] = False
        return False

    for start in nodes:
        if backtrack(start):
            return path
    return []

def make_params(rng, adj, nodes, edge_list):
    return {}

def check(adj, nodes, edge_list, params, answer):
    import itertools

    if not answer:
        # Check if Hamiltonian path is impossible
        n = len(nodes)
        if n == 0:
            return (True, "empty graph")
        # Try all permutations
        for perm in itertools.permutations(nodes):
            valid = True
            for i in range(n - 1):
                if perm[i+1] not in adj[perm[i]]:
                    valid = False
                    break
            if valid:
                return (False, "Hamiltonian path exists but answer is empty")
        return (True, "no Hamiltonian path exists")
    # Check if answer is a valid Hamiltonian path
    if len(answer) != len(nodes):
        return (False, "path length is incorrect")
    for i in range(len(answer) - 1):
        if answer[i+1] not in adj[answer[i]]:
            return (False, "invalid edge in path")
    # Check if all nodes are visited exactly once
    if len(set(answer)) != len(nodes):
        return (False, "repeated or missing nodes")
    return (True, "valid Hamiltonian path")
