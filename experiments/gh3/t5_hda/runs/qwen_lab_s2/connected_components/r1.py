def solve(adj, nodes, edge_list, params):
    visited = set()
    result = []
    for node in nodes:
        if node not in visited:
            visited.add(node)
            result.append(node)
            stack = [node]
            while stack:
                current = stack.pop()
                for neighbor in adj[current]:
                    if neighbor not in visited:
                        visited.add(neighbor)
                        stack.append(neighbor)
    return result
