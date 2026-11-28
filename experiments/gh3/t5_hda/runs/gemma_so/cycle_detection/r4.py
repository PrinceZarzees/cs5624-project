import sys
    sys.setrecursionlimit(10000)

    def solve(adj, nodes, edge_list, params):
        visited = {} # node -> parent
        cycle = []

        def dfs(u, p):
            nonlocal cycle
            visited[u] = p
            for v in adj[u]:
                if v == p:
                    continue
                if v in visited:
                    path = []
                    curr = u
                    while curr is not None and curr != v:
                        path.append(curr)
                        curr = visited.get(curr)
                    if curr == v:
                        path.append(v)
                        cycle = path[::-1]
                        return True
                else:
                    if dfs(v, u):
                        return True
            return False

        for node in nodes:
            if node not in visited:
                if dfs(node, None):
                    break
        return cycle
