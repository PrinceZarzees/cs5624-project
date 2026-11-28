import sys

# Increase recursion depth to handle deep DFS trees for up to 2000 nodes.
sys.setrecursionlimit(5000)

def solve(adj, nodes, edge_list, params):
    """
    Finds a cycle in an undirected simple graph.
    Returns a list of nodes representing the cycle, or [] if no cycle exists.
    """
    visited = set()
    parent = {}
    cycle = []

    def dfs(u, p):
        nonlocal cycle
        visited.add(u)
        parent[u] = p
        for v in adj[u]:
            if v == p:
                if v in visited:
                    # A cycle is detected when we find a neighbor that is already visited
                    # and is not the parent of the current node.
                    # In an undirected graph, this node must be an ancestor in the DFS tree.
                    path = []
                    curr = u
                    # Backtrack from the current node u to the ancestor v using the parent pointers.
                    while curr is not None and curr != v:
                        path.append(curr)
                        curr = parent.get(curr)
                    
                    if curr == v:
                        path.append(v)
                        # The path is [u, ..., v], so reverse it to get [v, ..., u].
                        cycle = path[::-1]
                        return True
                    else:
                        # This part should not be reachable in an undirected graph.
                        pass
                else:
                    if dfs(v, u):
                        return True
        return False

    # Iterate through all nodes to handle disconnected components.
    for node in nodes:
        if node not in visited:
            if dfs(node, None):
                break
                
    return cycle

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
        parent = {}
        for node in nodes:
            if node not in visited:
                stack = [(node, None)]
                visited.add(node)
                parent[node] = None
                while stack:
                    u, p = stack.pop()
                    for v in adj[u]:
                        if v != p:
                            if v in visited:
                                return False, "Cycle exists but not found"
                            visited.add(v)
                            parent[v] = u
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
