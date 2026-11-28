import sys

def solve(adj, nodes, edge_list, params):
    """
    Finds a cycle in an undirected simple graph.
    Returns a list of nodes representing the cycle, or [] if no cycle exists.
    
    The algorithm uses an iterative Depth First Search (DFS) to identify back-edges.
    In an undirected graph, a back-edge (an edge to an ancestor in the DFS tree
    that is not the immediate parent) indicates the existence of a cycle.
    """
    # visited state: 0 = unvisited, 1 = visiting (in current stack), 2 = visited (finished)
    visited = {node: 0 for node in nodes}
    parent = {node: None for node in nodes}
    
    for start_node in nodes:
        if visited[start_node] == 0:
            # stack stores (current_node, parent_node, iterator_of_neighbors)
            stack = [(start_node, None, iter(adj[start_node]))]
            visited[start_node] = 1
            
            while stack:
                u, p, neighbors = stack[-1]
                try:
                    v = next(neighbors)
                    if v != p:
                        if visited[v] == 1:
                            # Cycle detected! v is an ancestor of u in the DFS tree.
                            curr = u
                            path = []
                            while curr != v:
                                path.append(curr)
                                curr = parent[curr]
                            path.append(v)
                            # The path is [u, ..., v], reverse it to get [v, ..., u]
                            return path[::-1]
                        elif visited[v] == 0:
                            # Standard DFS: mark as visiting and push to stack
                            visited[v] = 1
                            parent[v] = u
                            stack.append((v, u, iter(adj[v]))
                except StopIteration:
                    # All neighbors of u have been processed
                    visited[u] = 2
                    stack.pop()
                    
    return []

def make_params(rng, adj, nodes, edge_list):
    """
    Returns the params dictionary for the given graph.
    """
    return {}

def check(adj, nodes, edge_list, params, answer):
    """
    Verifies the cycle found by solve.
    """
    # If no cycle was found, check if the graph is actually acyclic.
    if not answer:
        visited = set()
        for node in nodes:
            if node not in visited:
                stack = [(node, None)]
                visited.add(node)
                while stack:
                    u, p = stack.pop()
                    for v in adj[u]:
                        if v != p:
                            if v in visited:
                                return False, "Cycle exists but not found"
                            visited.add(v)
                            stack.append((v, u))
        return True, ""
    
    # If a cycle was found, verify its properties.
    if len(answer) < 3:
        return False, "Cycle must have at least 3 nodes"
    
    if len(set(answer)) != len(answer):
        return False, "Cycle nodes must be distinct"
        
    for i in range(len(answer)):
        u = answer[i]
        v = answer[(i + 1) % len(answer)]
        if v not in adj[u]:
            return False, f"Edge ({u}, {v}) does not exist"
    
    return True, ""
