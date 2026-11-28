import sys

# Increase recursion depth just in case, though we use iterative DFS.
sys.setrecursionlimit(10000)

def solve(adj, nodes, edge_list, params):
    """
    Finds a cycle in an undirected graph.
    Returns a list of nodes forming a cycle, or [] if no cycle exists.
    """
    # visited maps node -> parent_node in the DFS tree
    # parent_node is None for the root of a DFS tree
    parent = {}
    # To track nodes currently in the recursion stack
    on_stack = set()
    
    for start_node in nodes:
        if start_node in parent:
            continue
            
        # stack stores (current_node, neighbor_index)
        # This mimics the recursive DFS call stack
        stack = [(start_node, 0)]
        parent[start_node] = None
        on_stack.add(start_node)
        
        while stack:
            u, idx = stack[-1]
            
            if idx < len(adj[u]):
                v = adj[u][idx]
                # Update the index for the next time we visit u
                stack[-1] = (u, idx + 1)
                
                if v == parent[u]:
                    continue
                
                if v in on_stack:
                    # Cycle detected! v is an ancestor of u.
                    # Trace back from u to v.
                    cycle = []
                    curr = u
                    while curr != v and curr is not None:
                        cycle.append(curr)
                        curr = parent[curr]
                    cycle.append(v)
                    return cycle[::-1]
                
                if v not in parent:
                    parent[v] = u
                    on_stack.add(v)
                    stack.append((v, 0))
            else:
                # Finished exploring all neighbors of u
                on_stack.remove(u)
                stack.pop()
                    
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
