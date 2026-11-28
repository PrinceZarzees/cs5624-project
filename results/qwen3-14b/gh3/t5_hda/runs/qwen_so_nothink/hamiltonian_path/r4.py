def solve(adj, nodes, edge_list, params):
    n = len(nodes)
    if n == 0:
        return []

    # For small graphs (n <= 9), use backtracking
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

    # For larger graphs, use iterative DFS with pruning
    # Check for disconnected components first
    from collections import deque

    def is_connected():
        if not nodes:
            return True
        visited = set()
        queue = deque([nodes[0]])
        visited.add(nodes[0])
        while queue:
            node = queue.popleft()
            for neighbor in adj[node]:
                if neighbor not in visited:
                    visited.add(neighbor)
                    queue.append(neighbor)
        return len(visited) == len(nodes)

    if not is_connected():
        return []

    # Try iterative DFS with pruning
    for start in nodes:
        visited = {node: False for node in nodes}
        path = []
        stack = [(start, iter(adj[start]))]
        visited[start] = True
        path.append(start)
        found = False

        while stack:
            node, neighbors = stack[-1]
            try:
                next_neighbor = next(neighbors)
                if not visited[next_neighbor]:
                    visited[next_neighbor] = True
                    path.append(next_neighbor)
                    stack.append((next_neighbor, iter(adj[next_neighbor])))
                    if len(path) == n:
                        found = True
                        break
            except StopIteration:
                stack.pop()
                path.pop()
                visited[node] = False

        if found:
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
