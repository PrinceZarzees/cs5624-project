from collections import deque

def solve(adj, nodes, edge_list, params):
    visited = set()
    result = []
    for node in nodes:
        if node not in visited:
            result.append(node)
            queue = deque([node])
            visited.add(node)
            while queue:
                current = queue.popleft()
                for neighbor in adj[current]:
                    if neighbor not in visited:
                        visited.add(neighbor)
                        queue.append(neighbor)
    return result
