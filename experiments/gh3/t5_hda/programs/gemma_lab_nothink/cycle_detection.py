import sys

# Increase recursion depth just in case, though we use an explicit stack
sys.setrecursionlimit(5000)

def solve(adj, nodes, edge_list, params):
    """
    Finds a cycle in an undirected graph using DFS.
    Returns a list of nodes forming a cycle, or [] if no cycle exists.
    """
    # visited: 0 = unvisited, 1 = visiting (in current path), 2 = visited (fully explored)
    status = {node: 0 for node in nodes}
    parent = {node: None for node in nodes}
    
    for start_node in nodes:
        if status[start_node] != 0:
            continue
            
        # Stack stores (current_node, neighbor_index)
        # Using a manual stack to simulate recursion and avoid depth issues
        stack = [(start_node, 0)]
        status[start_node] = 1
        
        while stack:
            u, idx = stack[-1]
            neighbors = adj.get(u, [])
            
            if idx < len(neighbors):
                v = neighbors[idx]
                # Update the index for the next time we see u
                stack[-1] = (u, idx + 1)
                
                if v == parent[u]:
                    continue
                
                if status[v] == 0:
                    # Found a back-edge to an ancestor
                    status[v] = 1
                    parent[v] = u
                    stack.append((v, 0))
                elif status[v] == 1:
                    # Cycle detected!
                    # Reconstruct path from u back to v
                    cycle = [u]
                    curr = u
                    while curr != v and curr is not None:
                        curr = parent[curr]
                        cycle.append(curr)
                    # The cycle is [u, parent[u], ..., v]
                    # Since we want a cycle, and v is the ancestor, 
                    # the list is already a valid cycle path.
                    return cycle
                else:
                    # Already fully explored, do nothing
                    pass
            else:
                # Finished exploring all neighbors of u
                status[u] = 2
                stack.pop()
                
    return []
