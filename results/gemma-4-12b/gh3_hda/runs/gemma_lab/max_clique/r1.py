import time

    def solve(adj, nodes, edge_list, params):
        start_time = time.time()
        node_to_idx = {node: i for i, node in enumerate(nodes)}
        n = len(nodes)
        adj_bitsets = [0] * n
        for u, v in edge_list:
            u_idx = node_to_idx[u]
            v_idx = node_to_idx[v]
            adj_bitsets[u_idx] |= (1 << v_idx)
            adj_bitsets[v_idx] |= (1 << u_idx)
            
        max_clique_bitset = 0
        max_clique_size = 0
        
        if hasattr(int, "bit_count"):
            def count_bits(n):
                return n.bit_count()
        else:
            def count_bits(n):
                return bin(n).count('1')

        def bron_kerbosch(P, R_bitset, X, R_size):
            nonlocal max_clique_bitset, max_clique_size
            
            if P == 0:
                if X == 0:
                    if R_size > max_clique_size:
                        max_clique_size = R_size
                        max_clique_bitset = R_bitset
                return
            
            if R_size + count_bits(P) <= max_clique_size:
                return
            
            if time.time() - start_time > 28:
                return

            combined = P | X
            pivot_idx = (combined).bit_length() - 1
            
            candidates = P & ~adj_bitsets[pivot_idx]
            temp_candidates = candidates
            while temp_candidates:
                v_idx = (temp_candidates & -temp_candidates).bit_length() - 1
                bron_kerbosch(P & adj_bitsets[v_idx], R_bitset | (1 << v_idx), X & adj_bitsets[v_idx], R_size + 1)
                P &= ~(1 << v_idx))
                X |= (1 << v_idx)
                temp_candidates &= ~(1 << v_idx))
                
        bron_kerbosch((1 << n) - 1, 0, 0, 0)
        
        result = []
        for i in range(n):
            if (max_clique_bitset >> i) & 1:
                result.append(nodes[i])
         return result
