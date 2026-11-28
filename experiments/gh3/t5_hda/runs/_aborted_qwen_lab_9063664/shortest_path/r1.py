def solve(adj, nodes, edge_list, params):
    from collections import deque
    source = params['source']
    target = params['target']
    if source == target:
        return [source]
    visited = {source}
    predecessors = {}
    queue = deque([source])
    while queue:
        u = queue.popleft()
        for v in adj[u]:
            if v not in visited:
                visited.add(v)
                predecessors[v] = u
                if v == target:
                    path = [target]
                    current = target
                    while current != source:
                        current = predecessors[current]
                        path.append(current)
                    return path[::-1]
                queue.append(v)
    return []
