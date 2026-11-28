def solve(adj, nodes, edge_list, params):
    visited = set()
    parent = {}
    
    for node in nodes:
        if node not in visited:
            stack = [(node, None, None)]  # (current node, parent node, path)
            visited.add(node)
            while stack:
                current, prev, path = stack.pop()
                if path is not None:
                    path.append(current)
                    if prev is not None and prev in path:
                        # Found a cycle
                        idx = path.index(prev)
                        cycle = path[idx:] + [prev]
                        return cycle
                    for neighbor in adj[current]:
                        if neighbor != prev and neighbor not in visited:
                            visited.add(neighbor)
                            stack.append((neighbor, current, path.copy()))
                else:
                    # Start of DFS
                    stack.append((current, prev, [current]))
    return []
