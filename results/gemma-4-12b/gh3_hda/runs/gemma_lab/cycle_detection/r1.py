def solve(adj, nodes, edge_list, params):
        visited = {}
        for start_node in nodes:
            if start_node not in visited:
                stack = [(start_node, None, iter(adj[start_node]))]
                visited[start_node] = None
                while stack:
                    u, p, neighbors = stack[-1]
                    try:
                        v = next(neighbors)
                        if v != p:
                            if v in visited:
                                cycle = [u]
                                curr = u
                                while curr != v:
                                    curr = visited[curr]
                                    cycle.append(curr)
                                return cycle
                            else:
                                visited[v] = u
                                stack.append((v, u, iter(adj[v])))
                    except StopIteration:
                        stack.pop()
        return []
