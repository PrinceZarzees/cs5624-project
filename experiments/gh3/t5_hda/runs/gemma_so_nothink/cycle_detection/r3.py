import sys

# Increase recursion depth just in case, though we use iterative DFS.
sys.setrecursionlimit(10000)

def solve(adj, nodes, edge_list, params):
    """
    Finds a cycle in an undirected graph.
    Returns a list of nodes forming a cycle, or [] if no cycle exists.
    """
    # visited maps node -> parent_node
    visited = {}
    
    for start_node in nodes:
        if start_node in visited:
            continue
            
        # Iterative DFS stack stores (current_node, parent_node)
        stack = [(start_node, None)]
        visited[start_node] = None
        
        while stack:
            u, p = stack.pop()
            
            for v in adj[u]:
                if v == p:
                    continue
                
                if v in visited:
                    # Cycle detected!
                    # We found an edge (u, v) where v was already visited
                    # and v is not the parent of u.
                    # Trace back from u to v using the parent pointers.
                    cycle = [u]
                    curr = u
                    while curr is not None and curr != v:
                        curr = visited[curr]
                        if curr is not None:
                            cycle.append(curr)
                    
                    # The cycle is [u, parent(u), ..., v]
                    # Since v is the node we closed the loop on, 
                    # and we stopped when curr == v, the list is correct.
                    # In a simple graph, if v is visited and v != p, 
                    # the path from v to u and the edge (u, v) form a cycle.
                    if len(cycle) >= 2:
                        # The cycle is [u, ..., v] and the edge (v, u) completes it.
                        # The list 'cycle' contains [u, p1, p2, ..., v]
                        # Since v is the node we closed the loop on, 
                        # and we stopped when curr == v, the list is correct.
                        # We must ensure the cycle has at least 3 nodes.
                        # In a simple graph, if v is visited and v != p, 
                        # the path from v to u and the edge (u, v) form a cycle.
                        # Because we only add to cycle if curr is not None,
                        # and we stop when curr == v, the last element is v.
                        # Let's double check the logic:
                        # If u=1, v=3, p=2. visited[1]=None, visited[2]=1, visited[3]=2.
                        # Edge (1,3) found. cycle=[1]. curr=1. 
                        # Loop 1: curr=visited[1]=None. Loop ends.
                        # Wait, the logic above is slightly flawed for the root.
                        
                        # Let's rewrite the trace back more robustly:
                        path = [u]
                        curr = u
                        while curr != v and curr is not None:
                            curr = visited[curr]
                            if curr is not None:
                                path.append(curr)
                        
                        if len(path) >= 3:
                             return path
                    else:
                         pass
                else:
                    visited[v] = u
                    stack.append((v, u))
                    
    return []

def solve(adj, nodes, edge_list, params):
    """
    Finds a cycle in an undirected graph.
    Returns a list of nodes forming a cycle, or [] if no cycle exists.
    """
    # visited maps node -> parent_node
    visited = {}
    
    for start_node in nodes:
        if start_node in visited:
            continue
            
        # Iterative DFS stack stores (current_node, parent_node)
        stack = [(start_node, None)]
        visited[start_node] = None
        
        while stack:
            u, p = stack.pop()
            
            for v in adj[u]:
                if v == p:
                    continue
                
                if v in visited:
                    # Cycle detected!
                    # Trace back from u to v using the parent pointers.
                    path = [u]
                    curr = u
                    while curr is not None and curr != v:
                        curr = visited[curr]
                        if curr is not None:
                            path.append(curr)
                    
                    # path is [u, p1, p2, ..., v]
                    # Since v is the node we closed the loop on, 
                    # and we stopped when curr == v, the list is correct.
                    if len(path) >= 3:
                        return path
                else:
                    visited[v] = u
                    stack.append((v, u))
                    
    return []

def make_params(rng, adj, nodes, edge_list):
    return {}

def check(adj, nodes, edge_list, params, answer):
    if not answer:
        # Check if there are actually no cycles
        # A graph has no cycles iff it is a forest (collection of trees)
        # Number of edges in a forest = nodes - components
        visited_set = set()
        components = 0
        for n in nodes:
            if n not in visited_set:
                components += 1
                q = [n]
                visited_set.add(n)
                while q:
                    curr = q.pop(0)
                    for neighbor in adj[curr]:
                        if neighbor not in visited_set:
                            visited_set.add(neighbor)
                            q.append(neighbor)
        if len(edge_list) == len(nodes) - components:
            return True, "No cycle"
        else:
            return False, "Cycle exists but none returned"
    
    # Check if the returned list is a valid cycle
    if len(answer) < 3:
        return False, "Cycle must have at least 3 nodes"
    
    # Check if all edges in the cycle exist in the graph
    for i in range(len(answer)):
        u = answer[i]
        v = answer[(i + 1) % len(answer)]
        if v not in adj[u]:
            return False, f"Edge ({u}, {v}) does not exist"
            
    # Check if it is a simple cycle (no repeated nodes except start/end)
    if len(set(answer)) != len(answer):
        return False, "Cycle contains repeated nodes"
        
    return True, "Valid cycle"
