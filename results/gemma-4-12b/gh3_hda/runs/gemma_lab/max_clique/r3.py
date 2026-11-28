import sys
import time

def solve(adj, nodes, edge_list, params):
    """
    Finds the maximum clique in an undirected simple graph.
    
    Args:
        adj: dict node -> list of neighbour nodes.
        nodes: list of all node ids.
        edge_list: list of (u, v) tuples, each undirected edge once.
        params: dict with the task inputs (empty in this case).
        
    Returns:
        A list of node ids forming the maximum clique.
    """
    sys.setrecursionlimit(3000)
    start_time = time.time()
    n = len(nodes)
    if n == 0:
        node_to_idx = {node: i for i, node in enumerate(nodes)}
        adj_bitsets = [0] * n
        for i, u in enumerate(nodes):
            for v in adj.get(u, []):
                v_idx = node_to_idx[v]
                adj_bitsets[i] |= (1 << v_idx)
        
        max_clique_size = 0
        best_clique_bitset = 0
        
        if hasattr(int, "bit_count"):
            def get_bit_count(n):
                return n.bit_count()
        else:
            def get_bit_count(n):
                return bin(n).count('1')

        def bron_kerbosch(P, R_size, R_bitset, X):
            nonlocal max_clique_size, best_clique_bitset
            
            # If P is empty, we have found a maximal clique
            if P == 0:
                if X == 0:
                    if R_size > max_clique_size:
                        max_clique_size = R_size
                        best_clique_bitset = R_bitset
                return
            
            # Pruning: if current clique size + remaining candidates <= max_clique_size
            if R_size + get_bit_count(P) <= max_clique_size:
                return
            
            # Time limit check
            if time.time() - start_time > 28:
                return
            
            # Pivot selection: pick a node from P | X
            pivot = (P | X).bit_length() - 1
            
            # Candidates are nodes in P that are NOT neighbors of the pivot
            candidates = P & ~adj_bitsets[pivot]
            
            while candidates:
                # Pick the lowest set bit as the next node to explore
                v = (candidates & -candidates).bit_length() - 1
                
                # Recursive call:
                # New P is nodes in P that are also neighbors of v
                # New R is current R plus node v
                # New X is nodes in X that are also neighbors of v
                bron_kerbosch(P & adj_bitsets[v], R_size + 1, R_bitset | (1 << v), X & adj_bitsets[v]))
                
                # Move v from P to X
                P &= ~(1 << v))
                X |= (1 << v))
                # Remove v from candidates
                candidates &= ~(1 << v))

        # Initial call: P is all nodes, R is empty, X is empty
        bron_kerbosch((1 << n) - 1, 0, 0, 0)
        
        result = []
        for i in range(n):
            if (best_clique_bitset >> i) & 1:
                result.append(nodes[i])
        return result
    else:
        return []
