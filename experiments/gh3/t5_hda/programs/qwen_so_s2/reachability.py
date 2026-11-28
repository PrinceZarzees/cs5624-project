from collections import deque

def solve(adj, nodes, edge_list, params):
    source = params['source']
    target = params['target']
    if source == target:
        return [source]
    visited = set([source])
    queue = deque([(source, [source])])
    while queue:
        current, path = queue.popleft()
        for neighbor in adj[current]:
            if neighbor == target:
                return path + [neighbor]
            if neighbor not in visited:
                visited.add(neighbor)
                queue.append((neighbor, path + [neighbor]))
    return []

def make_params(rng, adj, nodes, edge_list):
    if not nodes:
        return None
    source = rng.choice(nodes)
    target = rng.choice(nodes)
    return {'source': source, 'target': target}

def check(adj, nodes, edge_list, params, answer):
    source = params['source']
    target = params['target']
    if answer:
        if answer[0] != source or answer[-1] != target:
            return (False, "path does not start/end correctly")
        for i in range(len(answer)-1):
            u, v = answer[i], answer[i+1]
            if v not in adj[u]:
                return (False, "invalid edge in path")
        return (True, "valid path")
    else:
        visited = set([source])
        queue = [source]
        while queue:
            current = queue.pop(0)
            if current == target:
                return (False, "path exists but answer is empty")
            for neighbor in adj[current]:
                if neighbor not in visited:
                    visited.add(neighbor)
                    queue.append(neighbor)
        return (True, "no path exists")
