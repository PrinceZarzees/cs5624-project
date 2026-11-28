import sys

def solve(adj, nodes, edge_list, params):
    """
    Finds a cycle in an undirected graph.
    Returns a list of nodes forming a cycle, or [] if no cycle exists.
    """
    visited = {} # node -> parent_node
    
    # The graph might be disconnected, so we iterate over all nodes
    for start_node in nodes:
        if start_node in visited:
            continue
            
        # Explicit stack for DFS: (current_node, parent_node)
        # We use a dictionary to track parents to reconstruct the path.
        stack = [(start_node, None)]
        visited[start_node] = None
        
        while stack:
            u, p = stack.pop()
            
            for v in adj.get(u, []):
                if v == p:
                    if v in visited:
                        # Cycle detected!
                        # The cycle is the path from u back to v 
                        # through the parent pointers, plus the edge (u, v).
                        cycle = [u]
                        curr = u
                        while curr != v and curr is not None:
                            curr = visited[curr]
                            if curr is not None:
                                cycle.append(curr)
                            else:
                                # This part should theoretically not be reached 
                                # if v is indeed an ancestor, but for safety:
                                break
                        
                        # If the loop finished and we didn't reach v, 
                        # it means v was visited but is not an ancestor.
                        # However, in a DFS, any back-edge (u, v) 
                        # where v is visited and v != parent[u] 
                        # implies v is an ancestor of u.
                        
                        # Let's double check the path reconstruction:
                        # If v is an ancestor, the path is u -> parent[u] -> ... -> v
                        # We need to ensure we actually reached v.
                        if cycle[-1] == v or (len(cycle) > 1 and cycle[-1] != v and v in cycle):
                            # Re-verify path to be safe
                            path = [u]
                            temp = u
                            while temp != v and temp is not None:
                                temp = visited[temp]
                                if temp is not None:
                                    path.append(temp)
                                else:
                                    break
                            if path[-1] == v:
                                return path
                        else:
                            # Fallback: if the simple parent trace failed, 
                            # it's because v is in a different branch.
                            # But in DFS, a back-edge always points to an ancestor.
                            # Let's re-trace carefully.
                            path = [u]
                            curr = u
                            while curr is not None and curr != v:
                                curr = visited[curr]
                                if curr is not None:
                                    path.append(curr)
                            if path[-1] == v:
                                return path
                    else:
                        visited[v] = u
                        stack.append((v, u))
                        
    return []
