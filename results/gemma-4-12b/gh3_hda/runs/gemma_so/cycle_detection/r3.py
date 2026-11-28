def solve(adj, nodes, edge_list, params):
        parent = {}
        visited = set()
        for start_node in nodes:
            if start_node not in visited:
                stack = [(start_node, None, iter(adj[start_node]))]
                visited.add(start_node)
                parent[start_node] = None
                while stack:
                    u, p, neighbors = stack[-1]
                    try:
                        v = next(neighbors)
                        if v == p:
                            continue
                        if v in visited:
                            # Cycle detected!
                            path = []
                            curr = u
                            while curr is not None and curr != v:
                                path.append(curr)
                                curr = parent[curr]
                            path.append(v)
                            return path[::-1]
                        else:
                            visited.add(v)
                            parent[v] = u
                            stack.append((v, u, iter(adj[v])))
                    except StopIteration:
                        stack.pop()
        return []
