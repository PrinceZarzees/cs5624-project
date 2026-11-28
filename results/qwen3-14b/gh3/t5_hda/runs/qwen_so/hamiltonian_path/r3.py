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
    
    def has_hamiltonian_path_conditions():
        count = 0
        for node in nodes:
            if len(adj[node]) == 1:
                count += 1
                if count > 2:
                    return False
        return True
    
    def find_hamiltonian_path():
        n = len(nodes)
        if n == 0:
            return []
        node_to_index = {node: i for i, node in enumerate(nodes)}
        index_to_node = {i: node for node, i in node_to_index.items()}
        adj_indices = {i: [node_to_index[neighbor] for neighbor in adj[index_to_node[i]]] for i in range(n)}
        for start_index in range(n):
            path = [index_to_node[start_index]]
            visited_mask = 1 << start_index
            stack = [(path, visited_mask)]
            while stack:
                current_path, current_mask = stack.pop()
                if len(current_path) == n:
                    return current_path
                current_node_index = node_to_index[current_path[-1]]
                neighbors = []
                for neighbor_index in adj_indices[current_node_index]:
                    if not (current_mask & (1 << neighbor_index)):
                        neighbors.append(neighbor_index)
                neighbors.sort(key=lambda x: len(adj_indices[x]))
                for neighbor_index in reversed(neighbors):
                    new_mask = current_mask | (1 << neighbor_index)
                    new_path = current_path + [index_to_node[neighbor_index]]
                    stack.append((new_path, new_mask))
        return []
    
    if not is_connected():
        return []
    if not has_hamiltonian_path_conditions():
        return []
    path = find_hamiltonian_path()
    return path if path else []

def make_params(rng, adj, nodes, edge_list):
    return {}

def check(adj, nodes, edge_list, params, answer):
    n = len(nodes)
    if answer == []:
        from itertools import permutations
        for perm in permutations(nodes):
            valid = True
            for i in range(n-1):
                u = perm[i]
                v = perm[i+1]
                if v not in adj[u]:
                    valid = False
                    break
            if valid:
                return (False, "Answer is empty but a path exists")
        return (True, "No Hamiltonian path exists")
    else:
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
