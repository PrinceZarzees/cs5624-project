def solve(adj, nodes, edge_list, params):
    visited = set()
    for node in nodes:
        if node not in visited:
            parent = {}
            stack = [(node, None)]
            visited.add(node)
            while stack:
                u, u_parent = stack[-1]
                for v in adj[u]:
                    if v == u_parent:
                        continue
                    if v not in visited:
                        visited.add(v)
                        parent[v] = u
                        stack.append((v, u))
                        break
                    else:
                        # Found a back edge, trace back to form the cycle
                        cycle = [u]
                        current = u
                        while current != v:
                            current = parent[current]
                            cycle.append(current)
                        cycle.append(v)
                        if len(cycle) >= 3:
                            return cycle
                else:
                    # No more children to explore
                    stack.pop()
    return []
