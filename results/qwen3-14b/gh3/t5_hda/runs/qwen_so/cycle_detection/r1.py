def solve(adj, nodes, edge_list, params):
    visited = set()
    for node in nodes:
        if node not in visited:
            stack = [(node, None, False)]
            path = []
            while stack:
                current, parent, visited_flag = stack.pop()
                if not visited_flag:
                    if current in visited:
                        continue
                    visited.add(current)
                    path.append(current)
                    stack.append((current, parent, True))
                    for neighbor in adj[current]:
                        if neighbor != parent:
                            if neighbor in path:
                                return path[path.index(neighbor):]
                            else:
                                stack.append((neighbor, current, False))
                else:
                    path.pop()
    return []

def make_params(rng, adj, nodes, edge_list):
    return {}

def check(adj, nodes, edge_list, params, answer):
    if not answer:
        visited = set()
        has_cycle = False
        for node in nodes:
            if node not in visited:
                stack = [(node, None, False)]
                path = []
                while stack:
                    current, parent, visited_flag = stack.pop()
                    if not visited_flag:
                        if current in visited:
                            continue
                        visited.add(current)
                        path.append(current)
                        stack.append((current, parent, True))
                        for neighbor in adj[current]:
                            if neighbor != parent:
                                if neighbor in path:
                                    has_cycle = True
                                    break
                                else:
                                    stack.append((neighbor, current, False))
                    else:
                        path.pop()
                if has_cycle:
                    break
        if has_cycle:
            return (False, "answer is empty but graph has cycle")
        else:
            return (True, "correct")
    else:
        if len(answer) < 3:
            return (False, "answer length <3")
        for i in range(len(answer)-1):
            u = answer[i]
            v = answer[i+1]
            if v not in adj[u]:
                return (False, f"missing edge between {u} and {v}")
        u = answer[-1]
        v = answer[0]
        if v not in adj[u]:
            return (False, f"missing edge between {u} and {v}")
        if len(set(answer[:-1])) != len(answer) -1:
            return (False, "repeated nodes in answer")
        visited = set()
        has_cycle = False
        for node in nodes:
            if node not in visited:
                stack = [(node, None, False)]
                path = []
                while stack:
                    current, parent, visited_flag = stack.pop()
                    if not visited_flag:
                        if current in visited:
                            continue
                        visited.add(current)
                        path.append(current)
                        stack.append((current, parent, True))
                        for neighbor in adj[current]:
                            if neighbor != parent:
                                if neighbor in path:
                                    has_cycle = True
                                    break
                                else:
                                    stack.append((neighbor, current, False))
                    else:
                        path.pop()
                if has_cycle:
                    break
        if not has_cycle:
            return (False, "graph has no cycle but answer is not empty")
        return (True, "correct")
