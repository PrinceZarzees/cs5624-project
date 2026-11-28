def solve(adj, nodes, edge_list, params):
    node_to_idx = {node: i for i, node in enumerate(nodes)}
    idx_to_node = {i: node for node, i in node_to_idx.items()}
    n = len(nodes)
    adj_indices = [[] for _ in range(n)]
    for u in nodes:
        for v in adj[u]:
            adj_indices[node_to_idx[u]].append(node_to_idx[v])
    degrees = [len(adj_indices[i]) for i in range(n)]
    sorted_nodes = sorted(range(n), key=lambda x: -degrees[x])
    neighbor_masks = [0] * n
    for i in range(n):
        mask = 0
        for j in adj_indices[i]:
            mask |= (1 << j)
        neighbor_masks[i] = mask
    exclude_count = [1 + len(adj_indices[i]) for i in range(n)]
    best = []
    max_size = 0
    initial_available_mask = (1 << n) - 1
    stack = [(initial_available_mask, n, [], False)]
    while stack:
        available_mask, available_count, current_solution, is_processed = stack.pop()
        if not is_processed:
            selected_idx = -1
            for idx in sorted_nodes:
                if available_mask & (1 << idx):
                    selected_idx = idx
                    break
            if selected_idx == -1:
                if len(current_solution) > max_size:
                    max_size = len(current_solution)
                    best = current_solution.copy()
                continue
            if len(current_solution) + available_count <= max_size:
                continue
            stack.append((available_mask, available_count, current_solution, True))
            new_mask_exclude = available_mask & ~(1 << selected_idx)
            new_available_count_exclude = available_count - 1
            stack.append((new_mask_exclude, new_available_count_exclude, current_solution, False))
            include_mask = (1 << selected_idx) | neighbor_masks[selected_idx]
            new_mask_include = available_mask & ~include_mask
            new_available_count_include = available_count - exclude_count[selected_idx]
            new_solution = current_solution + [idx_to_node[selected_idx]]
            stack.append((new_mask_include, new_available_count_include, new_solution, False))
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
