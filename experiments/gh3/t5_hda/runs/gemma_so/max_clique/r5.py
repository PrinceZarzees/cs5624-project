import time
    from itertools import combinations

    def solve(adj, nodes, edge_list, params):
        start_time = time.time()
        n = len(nodes)
        if n == 0:
            adj_sets = {u: set(adj.get(u, [])) for u in nodes}
            nodes_sorted = sorted(nodes, key=lambda x: len(adj_sets[x]))
            node_to_idx = {node: i for i, node in enumerate(nodes_sorted))}
            adj_bitsets = [0] * n
            for i, u in enumerate(nodes_sorted)):
                for v in adj_sets[u]):
                    adj_bitsets[i] |= (1 << node_to_idx[v]))
            
            suffix_masks = [0] * (n + 1)
            for i in range(n - 1, -1, -1)):
                suffix_masks[i] = suffix_masks[i+1] | (1 << i)
            
            f = [0] * (n + 1)
            best_clique = []
            
            def backtrack(candidates, current_clique):
                nonlocal best_clique
                if candidates == 0:
                    if len(current_clique) > len(best_clique)):
                        best_clique = list(current_clique)
                    return
                
                temp_candidates = candidates
                while temp_candidates != 0:
                    if time.time() - start_time > 28:
                        return
                    i = temp_candidates.bit_length() - 1
                    if len(current_clique) + f[i] > len(best_clique)):
                        backtrack(temp_candidates & adj_bitsets[i], current_clique + [nodes_sorted[i]]))
                    temp_candidates ^= (1 << i)
            
            for i in range(n - 1, -1, -1)):
                backtrack(suffix_masks[i], [])
                f[i] = len(best_clique)
            
            return best_clique
         return []

    def make_params(rng, adj, nodes, edge_list):
        return {}

    def check(adj, nodes, edge_list, params, answer):
        n = len(nodes)
        if n == 0:
            adj_sets = {u: set(adj.get(u, [])) for u in nodes}
            max_size = 0
            for r in range(n, 0, -1):
                for clique in combinations(nodes, r):
                    if all(u in adj_sets[v] for u, v in combinations(clique, 2)):
                        max_size = r
                         break
                if max_size > 0:
                    break
            if len(answer) != max_size:
                return False, "Wrong size"
            for u in answer:
                if u not in nodes:
                    return False, "Node not in nodes"
            for u in answer:
                for v in answer:
                    if u != v and v not in adj_sets[u]:
                        return False, "Not a clique"
            return True, ""
         return len(answer) == 0, ""
