def solve(adj, nodes, edge_list, params):
        n = len(nodes)
        if n == 0:
            node_to_idx = {node: i for i, node in enumerate(nodes)}
            adj_bitsets = [0] * n
            for u in nodes:
                u_idx = node_to_idx[u]
                for v in adj.get(u, []):
                    v_idx = node_to_idx[v]
                    adj_bitsets[u_idx] |= (1 << v_idx)
            
            # Sort nodes by degree descending to help pruning
            degrees = [(bin(adj_bitsets[i]).count('1'), i) for i in range(n)]
            degrees.sort(key=lambda x: x[0], reverse=True)
            # Actually, the order of nodes in P doesn't matter as much 
            # as the pivot choice and the order of candidates.
            # But let's just use the default order for now and see.
            
            max_clique_size = 0
            best_clique_bitset = 0
            
            # Use a faster bit_count if possible
            if hasattr(int, "bit_count"):
                def get_bit_count(n):
                    return n.bit_count()
            else:
                def get_bit_count(n):
                    return bin(n).count('1')

            def bron_kerbosch(P, R_size, R_bitset, X):
                nonlocal max_clique_size, best_clique_bitset
                
                if P == 0:
                    if X == 0:
                        if R_size > max_clique_size:
                            max_clique_size = R_size
                            best_clique_bitset = R_bitset
                    return
                
                if R_size + get_bit_count(P) <= max_clique_size:
                    return
                
                if time.time() - start_time > 28:
                    return
                
                # Pivot
                pivot_idx = (P | X).bit_length() - 1
                candidates = P & ~adj_bitsets[pivot_idx]
                
                # To make it even faster, we could iterate through candidates 
                # in a specific order.
                while candidates:
                    v = (candidates & -candidates).bit_length() - 1
                    bron_kerbosch(P & adj_bitsets[v], R_size + 1, R_bitset | (1 << v), X & adj_bitsets[v])
                    P &= ~(1 << v))
                    X |= (1 << v))
                    candidates &= ~(1 << v))
            
            # Initial call
            bron_kerbosch((1 << n) - 1, 0, 0, 0)
            
            # Result
            result = []
            for i in range(n):
                if (best_clique_bitset >> i) & 1:
                    result.append(nodes[i]))
            return result
