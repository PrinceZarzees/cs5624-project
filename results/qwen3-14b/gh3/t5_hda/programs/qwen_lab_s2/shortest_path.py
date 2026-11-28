from collections import deque

def solve(adj, nodes, edge_list, params):
    source = params['source']
    target = params['target']
    if source == target:
        return [source]
    visited = set([source])
    prev = {}
    queue = deque([source])
    found = False
    while queue and not found:
        current = queue.popleft()
        for neighbor in adj[current]:
            if neighbor not in visited:
                visited.add(neighbor)
                prev[neighbor] = current
                queue.append(neighbor)
                if neighbor == target:
                    found = True
                    break
    if target not in prev:
        return []
    path = []
    current = target
    while current != source:
        path.append(current)
        current = prev[current]
    path.append(source)
    path.reverse()
    return path
