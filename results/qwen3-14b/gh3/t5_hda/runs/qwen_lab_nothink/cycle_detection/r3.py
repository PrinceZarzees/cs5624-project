def solve(adj, nodes, edge_list, params):
    visited = set()
    parent = {}
    
    for node in nodes:
        if node not in visited:
            stack = [(node, None, [])]
            while stack:
                current, prev, path = stack.pop()
                if current in visited:
                    if prev is not None and current in path:
                        # Found a cycle
                        idx = path.index(current)
                        cycle = path[idx:] + [current]
                        return cycle
                    continue
                visited.add(current)
                path.append(current)
                for neighbor in adj[current]:
                    if neighbor == prev:
                        continue
                    if neighbor in visited:
                        if neighbor in path:
                            idx = path.index(neighbor)
                            cycle = path[idx:] + [neighbor]
                            return cycle
                        continue
                    parent[neighbor] = current
                    stack.append((neighbor, current, path.copy()))
    return []
