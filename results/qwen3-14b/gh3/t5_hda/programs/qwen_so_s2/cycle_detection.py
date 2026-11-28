def solve(adj, nodes, edge_list, params):
    visited = set()
    parent = {}
    
    for node in nodes:
        if node not in visited:
            stack = [(node, None)]
            while stack:
                current, parent_node = stack.pop()
                if current in visited:
                    continue
                visited.add(current)
                parent[current] = parent_node
                for neighbor in adj[current]:
                    if neighbor == parent_node:
                        continue
                    if neighbor in visited:
                        # Found a cycle
                        cycle = [current]
                        temp = current
                        while True:
                            temp = parent.get(temp)
                            if temp is None:
                                break
                            cycle.append(temp)
                            if temp == neighbor:
                                break
                        if temp == neighbor:
                            cycle.reverse()
                            return cycle
                    else:
                        stack.append( (neighbor, current) )
    return []

def make_params(rng, adj, nodes, edge_list):
    return {}

def check(adj, nodes, edge_list, params, answer):
    if not answer:
        # Check if graph is acyclic
        visited = set()
        parent = {}
        has_cycle = False
        for node in nodes:
            if node not in visited:
                stack = [(node, None)]
                while stack:
                    current, parent_node = stack.pop()
                    if current in visited:
                        continue
                    visited.add(current)
                    parent[current] = parent_node
                    for neighbor in adj[current]:
                        if neighbor == parent_node:
                            continue
                        if neighbor in visited:
                            has_cycle = True
                            break
                        stack.append( (neighbor, current) )
                    if has_cycle:
                        break
                if has_cycle:
                    break
        if has_cycle:
            return (False, "Expected no cycle but graph has one")
        else:
            return (True, "Correct empty answer")
    else:
        # Check if answer is a valid cycle
        if len(answer) < 3:
            return (False, "Cycle must have at least 3 nodes")
        for i in range(len(answer) - 1):
            u = answer[i]
            v = answer[i + 1]
            if v not in adj[u]:
                return (False, f"Missing edge between {u} and {v}")
        u = answer[-1]
        v = answer[0]
        if v not in adj[u]:
            return (False, f"Missing edge between {u} and {v}")
        # Check for repeated nodes (except first and last)
        seen = set()
        for node in answer[:-1]:
            if node in seen:
                return (False, "Cycle contains repeated nodes")
            seen.add(node)
        # Check if the graph has at least one cycle
        visited = set()
        parent = {}
        has_cycle = False
        for node in nodes:
            if node not in visited:
                stack = [(node, None)]
                while stack:
                    current, parent_node = stack.pop()
                    if current in visited:
                        continue
                    visited.add(current)
                    parent[current] = parent_node
                    for neighbor in adj[current]:
                        if neighbor == parent_node:
                            continue
                        if neighbor in visited:
                            has_cycle = True
                            break
                        stack.append( (neighbor, current) )
                    if has_cycle:
                        break
                if has_cycle:
                    break
        if not has_cycle:
            return (False, "Graph has no cycle but answer is non-empty")
        return (True, "Correct cycle")
