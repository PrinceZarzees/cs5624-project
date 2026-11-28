def solve(adj, nodes, edge_list, params):
    visited = set()
    parent = {}
    for node in nodes:
        if node not in visited:
            stack = [(node, None)]
            visited.add(node)
            parent[node] = None
            while stack:
                u, u_parent = stack[-1]
                found_cycle = False
                for v in adj[u]:
                    if v == u_parent:
                        continue
                    if v not in visited:
                        visited.add(v)
                        parent[v] = u
                        stack.append((v, u))
                        found_cycle = True
                        break
                if not found_cycle:
                    stack.pop()
                else:
                    continue
                # Check for cycle
                for v in adj[u]:
                    if v == u_parent:
                        continue
                    if v in visited and v != parent[u]:
                        # Found a cycle
                        cycle = []
                        current = u
                        while current != v:
                            cycle.append(current)
                            current = parent[current]
                        cycle.append(v)
                        cycle.reverse()
                        if len(cycle) >= 3:
                            return cycle
    return []
