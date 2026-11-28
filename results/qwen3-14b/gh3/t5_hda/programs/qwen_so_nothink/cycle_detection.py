def solve(adj, nodes, edge_list, params):
    visited = set()
    parent = {}
    cycle = []

    def dfs(node, path):
        visited.add(node)
        path.append(node)
        for neighbor in adj[node]:
            if neighbor == parent.get(node):
                continue
            if neighbor in visited:
                # Found a cycle
                idx = path.index(neighbor)
                cycle.extend(path[idx:])
                return True
            parent[neighbor] = node
            if dfs(neighbor, path):
                return True
        path.pop()
        return False

    for node in nodes:
        if node not in visited:
            if dfs(node, []):
                return cycle
    return []

def make_params(rng, adj, nodes, edge_list):
    return {}

def check(adj, nodes, edge_list, params, answer):
    if answer:
        # Check if answer forms a cycle
        if len(answer) < 3:
            return (False, "Cycle must have at least 3 nodes")
        for i in range(len(answer)):
            u = answer[i]
            v = answer[(i + 1) % len(answer)]
            if v not in adj[u]:
                return (False, f"Edge {u}-{v} not in graph")
        # Check if the graph has a cycle
        visited = set()
        parent = {}
        has_cycle = False

        def dfs_cycle(node):
            nonlocal has_cycle
            visited.add(node)
            for neighbor in adj[node]:
                if neighbor == parent.get(node):
                    continue
                if neighbor in visited:
                    has_cycle = True
                    return
                parent[neighbor] = node
                dfs_cycle(neighbor)

        for node in nodes:
            if node not in visited:
                dfs_cycle(node)
        if not has_cycle:
            return (False, "Graph has no cycle")
        return (True, "Valid cycle")
    else:
        # Check if graph has no cycle
        visited = set()
        parent = {}
        has_cycle = False

        def dfs_cycle(node):
            nonlocal has_cycle
            visited.add(node)
            for neighbor in adj[node]:
                if neighbor == parent.get(node):
                    continue
                if neighbor in visited:
                    has_cycle = True
                    return
                parent[neighbor] = node
                dfs_cycle(neighbor)

        for node in nodes:
            if node not in visited:
                dfs_cycle(node)
        if has_cycle:
            return (False, "Graph has a cycle")
        return (True, "Valid empty answer")
