def solve(adj, nodes, edge_list, params):
    current_nodes = set(nodes)
    best = []
    max_size = 0

    stack = [(current_nodes, [], False)]

    while stack:
        current_set, current_solution, is_processed = stack.pop()
        if not is_processed:
            if len(current_solution) + len(current_set) <= max_size:
                continue
            degrees = {}
            for node in current_set:
                degrees[node] = len(adj[node])
            if not degrees:
                if len(current_solution) > max_size:
                    max_size = len(current_solution)
                    best = current_solution.copy()
                continue
            node = max(degrees, key=degrees.get)
            stack.append((current_set, current_solution, True))
            new_set_exclude = current_set - {node}
            stack.append((new_set_exclude, current_solution, False))
            new_set_include = current_set - {node} - set(adj[node])
            stack.append((new_set_include, current_solution + [node], False))
        else:
            if len(current_solution) > max_size:
                max_size = len(current_solution)
                best = current_solution.copy()
    return best

def make_params(rng, adj, nodes, edge_list):
    return {}

def check(adj, nodes, edge_list, params, answer):
    for u in answer:
        for v in answer:
            if u != v and v in adj[u]:
                return (False, f"Edge between {u} and {v}")
    max_size = 0
    best = []
    from itertools import combinations
    n = len(nodes)
    for size in range(n, 0, -1):
        for subset in combinations(nodes, size):
            valid = True
            for u in subset:
                for v in subset:
                    if u != v and v in adj[u]:
                        valid = False
                        break
                if not valid:
                    break
            if valid:
                if size > max_size:
                    max_size = size
                    best = subset
                elif size == max_size:
                    best = subset
                break
        if max_size == size:
            break
    if len(answer) != len(best):
        return (False, f"Expected size {len(best)}, got {len(answer)}")
    for subset in combinations(nodes, len(best)):
        if set(subset) == set(answer):
            return (True, "")
    return (False, "Not a maximum independent set")
