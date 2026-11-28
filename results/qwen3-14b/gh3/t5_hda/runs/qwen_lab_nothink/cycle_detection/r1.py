def solve(adj, nodes, edge_list, params):
    visited = set()
    parent = {}
    cycle = []

    def dfs(node):
        visited.add(node)
        for neighbor in adj[node]:
            if neighbor == parent.get(node):
                continue
            if neighbor in visited:
                # Found a cycle
                cycle.append(node)
                cycle.append(neighbor)
                # Reconstruct the cycle path
                current = node
                while current != neighbor:
                    current = parent[current]
                    cycle.append(current)
                return True
            parent[neighbor] = node
            if dfs(neighbor):
                return True
        return False

    for node in nodes:
        if node not in visited:
            if dfs(node):
                return cycle
    return []
