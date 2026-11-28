from collections import deque

def solve(adj, nodes, edge_list, params):
    source = params['source']
    target = params['target']
    if source == target:
        return [source]
    visited = set()
    parent = {}
    queue = deque([source])
    visited.add(source)
    parent[source] = None
    found = False
    while queue:
        current = queue.popleft()
        for neighbor in adj[current]:
            if neighbor not in visited:
                visited.add(neighbor)
                parent[neighbor] = current
                if neighbor == target:
                    found = True
                    break
                queue.append(neighbor)
        if found:
            break
    if target not in parent:
        return []
    path = []
    current = target
    while current is not None:
        path.append(current)
        current = parent[current]
    path.reverse()
    return path

def make_params(rng, adj, nodes, edge_list):
    if not nodes:
        return None
    u = rng.choice(nodes)
    v = rng.choice(nodes)
    return {'source': u, 'target': v}

def check(adj, nodes, edge_list, params, answer):
    source = params['source']
    target = params['target']
    if not answer:
        visited = set([source])
        queue = deque([source])
        while queue:
            current = queue.popleft()
            if current == target:
                return (False, "No path exists but answer is empty")
            for neighbor in adj[current]:
                if neighbor not in visited:
                    visited.add(neighbor)
                    queue.append(neighbor)
        return (True, "No path exists")
    else:
        if answer[0] != source or answer[-1] != target:
            return (False, "Path does not start or end correctly")
        for i in range(len(answer)-1):
            u, v = answer[i], answer[i+1]
            if v not in adj[u]:
                return (False, "Invalid edge in path")
        visited = set([source])
        queue = deque([(source, 0)])
        min_dist = None
        while queue:
            current, dist = queue.popleft()
            if current == target:
                min_dist = dist
                break
            for neighbor in adj[current]:
                if neighbor not in visited:
                    visited.add(neighbor)
                    queue.append((neighbor, dist + 1))
        if min_dist is None:
            return (False, "No path exists but answer is not empty")
        if len(answer) - 1 != min_dist:
            return (False, "Path is not the shortest possible")
        return (True, "Valid and optimal path")
