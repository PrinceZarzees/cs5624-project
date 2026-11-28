def solve(adj, nodes, edge_list, params):
    visited = set()
    for node in nodes:
        if node not in visited:
            stack = [(node, None)]
            visited.add(node)
            path_set = {node}
            path_list = [node]
            while stack:
                u, u_parent = stack[-1]
                found_cycle = False
                for v in adj[u]:
                    if v == u_parent:
                        continue
                    if v not in visited:
                        visited.add(v)
                        stack.append((v, u))
                        path_set.add(v)
                        path_list.append(v)
                        found_cycle = True
                        break
                if not found_cycle:
                    stack.pop()
                    removed = path_list.pop()
                    path_set.remove(removed)
                for v in adj[u]:
                    if v == u_parent:
                        continue
                    if v in path_set:
                        idx = path_list.index(v)
                        cycle = path_list[idx:] + [v]
                        if len(cycle) >= 3:
                            return cycle
    return []
