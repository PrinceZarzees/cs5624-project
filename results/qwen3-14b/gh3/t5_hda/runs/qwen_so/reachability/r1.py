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
            if neighbor not in visited:
                if neighbor == target:
                    return path + [neighbor]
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
        if not all(node in nodes for node in answer):
            return (False, "Answer contains nodes not in the graph")
        if answer[0] != source or answer[-1] != target:
            return (False, "Path does not start at source or end at target")
        for i in range(len(answer) - 1):
            u, v = answer[i], answer[i+1]
            if v not in adj[u]:
                return (False, f"Edge {u}-{v} not present in adjacency list")
        return (True, "Valid path found")
    else:
        visited = set([source])
        queue = deque([source])
        while queue:
            current = queue.popleft()
            for neighbor in adj[current]:
                if neighbor not in visited:
                    visited.add(neighbor)
                    queue.append(neighbor)
        if target in visited:
            return (False, "There is a path but answer is empty")
        else:
            return (True, "No path exists, answer is correct")
