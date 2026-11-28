from collections import deque

def solve(adj, nodes, edge_list, params):
    visited = set()
    result = []
    for node in nodes:
        if node not in visited:
            queue = deque([node])
            visited.add(node)
            while queue:
                current = queue.popleft()
                for neighbor in adj[current]:
                    if neighbor not in visited:
                        visited.add(neighbor)
                        queue.append(neighbor)
            result.append(node)
    return result
