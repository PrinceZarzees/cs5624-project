def solve(adj, nodes, edge_list, params):
    source = params['source']
    target = params['target']
    if source == target:
        return [source]
    visited = set()
    queue = [(source, [source])]
    while queue:
        node, path = queue.pop(0)
        if node == target:
            return path
        if node in visited:
            continue
        visited.add(node)
        for neighbor in adj[node]:
            if neighbor not in visited:
                queue.append((neighbor, path + [neighbor]))
    return []

def make_params(rng, adj, nodes, edge_list):
    if not nodes:
        return None
    source = rng.choice(nodes)
    target = rng.choice(nodes)
    if source == target:
        return {'source': source, 'target': target}
    return {'source': source, 'target': target}

def check(adj, nodes, edge_list, params, answer):
    source = params['source']
    target = params['target']
    if source == target:
        return (answer == [source], "source and target must be same")
    if not answer:
        # Check if source and target are in same component
        visited = set()
        queue = [source]
        while queue:
            node = queue.pop(0)
            if node == target:
                return (False, "path exists but answer is empty")
            if node in visited:
                continue
            visited.add(node)
            for neighbor in adj[node]:
                if neighbor not in visited:
                    queue.append(neighbor)
        return (True, "no path exists")
    # Check if answer is valid
    if answer[0] != source or answer[-1] != target:
        return (False, "path does not start/end with source/target")
    for i in range(len(answer) - 1):
        u, v = answer[i], answer[i+1]
        if v not in adj[u]:
            return (False, "invalid edge in path")
    # Check if there's a shorter path
    visited = set()
    queue = [(source, [source])]
    while queue:
        node, path = queue.pop(0)
        if node == target:
            if len(path) < len(answer):
                return (False, "shorter path exists")
            return (True, "valid path")
        if node in visited:
            continue
        visited.add(node)
        for neighbor in adj[node]:
            if neighbor not in visited:
                queue.append((neighbor, path + [neighbor]))
    return (True, "valid path")
