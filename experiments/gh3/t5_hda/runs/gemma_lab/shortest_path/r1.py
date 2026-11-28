def solve(adj, nodes, edge_list, params):
            source = params['source']
            target = params['target']
            if source == target:
                return [source]
            queue = deque([source])
            parent = {source: None}
            while queue:
                u = queue.popleft()
                if u == target:
                    path = []
                    curr = target
                    while curr is not None:
                        path.append(curr)
                        curr = parent[curr]
                    return path[::-1]
                for v in adj.get(u, []):
                    if v not in parent:
                        parent[v] = u
                        queue.append(v)
            return []
