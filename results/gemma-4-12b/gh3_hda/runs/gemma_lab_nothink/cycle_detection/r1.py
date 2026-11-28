import sys

# Increase recursion depth just in case, though we use an explicit stack
sys.setrecursionlimit(5000)

def solve(adj, nodes, edge_list, params):
    """
    Finds a cycle in an undirected graph.
    Returns a list of nodes forming a cycle, or [] if no cycle exists.
    """
    visited = set()
    parent = {}
    
    # The graph might be disconnected, so we iterate over all nodes
    for start_node in nodes:
        if start_node in visited:
            continue
            
        # Explicit stack for DFS to avoid recursion limits
        # Stack stores (current_node, parent_node)
        stack = [(start_node, None)]
        visited.add(start_node)
        parent[start_node] = None
        
        while stack:
            u, p = stack.pop()
            
            for v in adj.get(u, []):
                if v == p:
                    continue
                
                if v in visited:
                    # Cycle detected!
                    # Reconstruct the cycle
                    cycle = [v, u]
                    curr = u
                    while curr != v and curr is not None:
                        curr = parent[curr]
                        if curr is not None:
                            cycle.append(curr)
                    
                    # The cycle is reconstructed backwards, but order doesn't matter
                    # as long as it's a valid cycle.
                    # Since we reached v from u, and v was already visited,
                    # the path from v to u in the DFS tree plus the edge (u, v)
                    # forms the cycle.
                    
                    # Let's refine the reconstruction:
                    # We found an edge (u, v) where v is already visited and v != parent[u].
                    # The cycle consists of the path from v to u in the DFS tree + edge (u, v).
                    path = [u]
                    temp = u
                    while temp != v and temp is not None:
                        temp = parent[temp]
                        if temp is not None:
                            path.append(temp)
                    
                    # path is [u, parent[u], ..., v]
                    # This is a valid cycle.
                    return path
                else:
                    visited.add(v)
                    parent[v] = u
                    stack.append((v, u))
                    
    return []
