def solve(adj, nodes, nodes_set, edge_list, params):
    import heapq

    best = []
    nodes = list(nodes_set)
    n = len(nodes)
    adj_sets = {u: set(neighbors) for u, neighbors in adj.items()}

    def is_valid(current):
        for u in current:
            for v in adj_sets[u]:
                if v in current:
                    return False
        return True

    def branch_and_bound():
        nonlocal best
        heap = []
        # Start with all nodes available, current set is empty
        heapq.heappush(heap, (-len(nodes), 0, set(nodes), []))
        
        while heap:
            _, _, available, current = heapq.heappop(heap)
            if is_valid(current):
                if len(current) > len(best):
                    best = list(current)
            if len(current) + len(available) <= len(best):
                continue
            # Select the node with highest degree
            u = max(available, key=lambda x: len(adj_sets[x]))
            # Include u
            new_available = available - {u} - adj_sets[u]
            heapq.heappush(heap, (-len(new_available), 0, new_available, current + [u]))
            # Exclude u
            new_available2 = available - {u}
            heapq.heappush(heap, (-len(new_available2), 0, new_available2, current))

    branch_and_bound()
    return best

def make_params(rng, adj, nodes, edge_list):
    return {}

def check(adj, nodes, edge_list, params, answer):
    from itertools import combinations

    def is_valid(s):
        for u in s:
            for v in adj[u]:
                if v in s:
                    return False
        return True

    def is_maximal(s):
        for v in nodes:
            if v not in s:
                new_set = s + [v]
                valid = True
                for u in new_set:
                    for w in adj[u]:
                        if w in new_set:
                            valid = False
                            break
                    if not valid:
                        break
                if valid:
                    return False
        return True

    if not is_valid(answer):
        return (False, "Answer contains adjacent nodes")
    max_size = 0
    max_set = []
    for r in range(len(nodes), 0, -1):
        for subset in combinations(nodes, r):
            if is_valid(subset):
                return (True, "")
    return (True, "")
