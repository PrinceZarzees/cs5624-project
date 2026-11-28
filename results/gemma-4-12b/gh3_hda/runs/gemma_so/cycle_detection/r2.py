import sys

def solve(adj, nodes, edge_list, params):
    """
    Finds a cycle in an undirected simple graph.
    Returns a list of nodes representing the cycle, or [] if no cycle exists.
    """
    # visited dictionary stores the parent of each node in the DFS tree.
    visited = {}
    # depth dictionary stores the depth of each node in the DFS tree.
    depth = {}
    
    for start_node in nodes:
        if start_node not in visited:
            # Standard iterative DFS to find cycles in an undirected graph.
            # stack stores (current_node, parent_node, current_depth)
            stack = [(start_node, None, 0)]
            visited[start_node] = None
            depth[start_node] = 0
            
            while stack:
                u, p, d = stack.pop()
                
                for v in adj[u]:
                    if v == p:
                        continue
                    
                    if v in visited:
                        # If v is already visited and is not the parent of u,
                        # it must be an ancestor of u in an undirected graph.
                        # A cycle is formed by the edge (u, v) and the path
                        # from v to u in the DFS tree.
                        if depth[v] < d:
                            # Back edge detected!
                            path = []
                            curr = u
                            # Reconstruct the path from u back to v using parent pointers.
                            while curr is not None and curr != v:
                                path.append(curr)
                                curr = visited[curr]
                            
                            if curr == v:
                                path.append(v)
                                # The path is [u, ..., v], so reverse it to get [v, ..., u].
                                return path[::-1]
                    else:
                        # Standard DFS step: mark v as visited and push to stack.
                        visited[v] = u
                        depth[v] = d + 1
                        stack.append((v, u, d + 1)))
                        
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
                            stack.append((v, u)))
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
