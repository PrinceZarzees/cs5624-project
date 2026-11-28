import sys

# Increase recursion depth for deep graphs, though we use iterative DFS to be safe.
sys.setrecursionlimit(5000)

def solve(adj, nodes, edge_list, params):
    """
    Finds a cycle in an undirected graph.
    Returns a list of nodes forming a cycle, or [] if no cycle exists.
    """
    visited = {} # node -> parent_node
    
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
                    # Reconstruct cycle:
                    # We need to trace back from u to v.
                    # Since v was visited before u, and v is not u's parent,
                    # there is a path from v to u that doesn't use the edge (u, v).
                    cycle = [u]
                    curr = u
                    while curr != v and curr is not None:
                        curr = visited[curr]
                        cycle.append(curr)
                    # The cycle is [u, parent_of_u, ..., v]
                    # The edge from v back to u is implied.
                    return cycle
                else:
                    visited[v] = u
                    stack.append((v, u))
                    
    return []

def make_params(rng, adj, nodes, edge_list):
    # This is a helper for the harness.
    return {}

def check(adj, nodes, edge_list, params, answer):
    # Brute force check for small graphs (<= 9 nodes)
    if not answer:
        # Check if there are actually no cycles
        # A graph has no cycles iff it is a forest (collection of trees)
        # Number of edges in a forest = nodes - components
        visited = set()
        components = 0
        for n in nodes:
            if n not in visited:
                components += 1
                q = [n]
                visited.add(n)
                while q:
                    curr = q.pop(0)
                    for neighbor in adj[curr]:
                        if neighbor not in visited:
                            visited.add(neighbor)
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
