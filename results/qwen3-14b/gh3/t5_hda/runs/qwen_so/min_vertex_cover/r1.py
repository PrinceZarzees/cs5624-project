import itertools

def solve(adj, nodes, edge_list, params):
    best = None
    def backtrack(current_edges, current_cover):
        nonlocal best
        if best is not None and len(current_cover) >= len(best):
            return
        if not current_edges:
            if best is None or len(current_cover) < len(best):
                best = list(current_cover)
            return
        degree = {}
        for u, v in current_edges:
            degree[u] = degree.get(u, 0) + 1
            degree[v] = degree.get(v, 0) + 1
        selected_edge = None
        max_deg = -1
        for edge in current_edges:
            u, v = edge
            deg = degree[u] + degree[v]
            if deg > max_deg:
                max_deg = deg
                selected_edge = edge
        u, v = selected_edge
        new_edges1 = [e for e in current_edges if e[0] != u and e[1] != u]
        current_cover.append(u)
        backtrack(new_edges1, current_cover)
        current_cover.pop()
        new_edges2 = [e for e in current_edges if e[0] != v and e[1] != v]
        current_cover.append(v)
        backtrack(new_edges2, current_cover)
        current_cover.pop()
    backtrack(edge_list, [])
    return best

def make_params(rng, adj, nodes, edge_list):
    return {}

def check(adj, nodes, edge_list, params, answer):
    for u, v in edge_list:
        if u not in answer and v not in answer:
            return (False, "Edge (%s, %s) not covered" % (u, v))
    min_size = len(answer)
    for i in range(1, len(nodes)+1):
        for subset in itertools.combinations(nodes, i):
            valid = True
            for u, v in edge_list:
                if u not in subset and v not in subset:
                    valid = False
                    break
            if valid:
                if i < min_size:
                    min_size = i
                    break
        if i >= min_size:
            break
    if len(answer) == min_size:
        return (True, "Valid and minimal")
    else:
        return (False, "Not minimal")
