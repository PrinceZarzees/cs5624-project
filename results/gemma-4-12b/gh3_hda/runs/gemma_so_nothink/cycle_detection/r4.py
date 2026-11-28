import sys

# Increase recursion depth just in case, though we use iterative DFS.
sys.setrecursionlimit(10000)

def solve(adj, nodes, edge_list, params):
    """
    Finds a cycle in an undirected graph.
    Returns a list of nodes forming a cycle, or [] if no cycle exists.
    """
    # visited maps node -> parent_node in the DFS tree
    visited = {}
    
    for start_node in nodes:
        if start_node in visited:
            continue
            
        # Iterative DFS stack stores (current_node, parent_node)
        # To correctly reconstruct the path, we need to know the parent 
        # in the DFS tree.
        stack = [(start_node, None)]
        visited[start_node] = None
        
        while stack:
            u, p = stack.pop()
            
            for v in adj[u]:
                if v == p:
                    continue
                
                if v in visited:
                    # Cycle detected! 
                    # v is an ancestor of u in the DFS tree.
                    # Trace back from u to v.
                    path = []
                    curr = u
                    while curr is not None:
                        path.append(curr)
                        if curr == v:
                            break
                        curr = visited[curr]
                    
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
