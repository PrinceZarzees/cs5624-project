from collections import deque

def solve(adj, nodes, edge_list, params):
    source = params['source']
    target = params['target']
    if source == target:
        return [source]
    visited = {source}
    parent = {}
    queue = deque([source])
    while queue:
        current = queue.popleft()
        for neighbor in adj[current]:
            if neighbor not in visited:
                visited.add(neighbor)
                parent[neighbor] = current
                queue.append(neighbor)
                if neighbor == target:
                    path = [target]
                    while path[-1] != source:
                        path.append(parent[path[-1]])
                    return path[::-1]
    return []
