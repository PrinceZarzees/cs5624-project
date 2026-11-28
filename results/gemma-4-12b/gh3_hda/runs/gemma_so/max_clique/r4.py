def solve(adj, nodes, edge_list, params):
            adj_sets = {u: set(adj.get(u, [])) for u in nodes}
            nodes_sorted = sorted(nodes, key=lambda x: len(adj_sets[x]), reverse=True)
            node_to_idx = {node: i for i, node in enumerate(nodes_sorted)}
            n = len(nodes_sorted)
            f = [0] * (n + 1)
            best_clique_for_f = [[]] * (n + 1)
            start_time = time.time()

            def backtrack(candidates, current_clique, best_clique_ref):
                if not candidates:
                    if len(current_clique) > len(best_clique_ref[0]):
                        best_clique_ref[0] = list(current_clique)
                    return
                
                while candidates:
                    if time.time() - start_time > 28: return
                    u = candidates[0]
                    if len(current_clique) + f[node_to_idx[u]] <= len(best_clique_ref[0]):
                        break
                    candidates.pop(0)
                    new_candidates = [w for w in candidates if w in adj_sets[u]]
                    backtrack(new_candidates, current_clique + [u], best_clique_ref)

            for i in range(n - 1, -1, -1):
                v = nodes_sorted[i]
                candidates = [u for u in nodes_sorted[i+1:] if u in adj_sets[v]]
                
                best_clique_ref = [list(best_clique_for_f[i+1])]
                backtrack(candidates, [v], best_clique_ref)
                
                f[i] = len(best_clique_ref[0])
                best_clique_for_f[i] = best_clique_ref[0]
                
            return best_clique_for_f[0]
