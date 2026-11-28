def solve(adj, nodes, edge_list, params):
    def is_connected():
        if not nodes:
            return True
        start = nodes[0]
        visited = set()
        stack = [start]
        visited.add(start)
        while stack:
            node = stack.pop()
            for neighbor in adj[node]:
                if neighbor not in visited:
                    visited.add(neighbor)
                    stack.append(neighbor)
        return len(visited) == len(nodes)
    
    def find_hamiltonian_path():
        n = len(nodes)
        for start in nodes:
            path = [start]
            visited = set([start])
            stack = [(path, visited)]
            while stack:
                current_path, current_visited = stack.pop()
                if len(current_path) == n:
                    return current_path
                current_node = current_path[-1]
                neighbors = [n for n in adj[current_node] if n not in current_visited]
                neighbors.sort(key=lambda x: len(adj[x]))  # heuristic
                for neighbor in neighbors:
                    new_path = current_path + [neighbor]
                    new_visited = current_visited.copy()
                    new_visited.add(neighbor)
                    stack.append((new_path, new_visited))
        return []
    
    if not is_connected():
        return []
    path = find_hamiltonian_path()
    return path if path else []

def make_params(rng, adj, nodes, edge_list):
    return {}

def check(adj, nodes, edge_list, params, answer):
    n = len(nodes)
    if len(answer) != n:
        return (False, "Length not equal to number of nodes")
    if set(answer) != set(nodes):
        return (False, "Missing nodes")
    for i in range(n-1):
        u = answer[i]
        v = answer[i+1]
        if v not in adj[u]:
            return (False, "Not a valid path")
    return (True, "Valid Hamiltonian path")
