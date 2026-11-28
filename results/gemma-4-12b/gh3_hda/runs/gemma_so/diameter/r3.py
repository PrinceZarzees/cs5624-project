def solve(adj, nodes, edge_list, params):
        num_nodes = len(nodes)
        if num_nodes == 0: return []
        if num_nodes == 1: return [nodes[0]]]
        
        node_to_idx = {node: i for i, node in enumerate(nodes))}
        adj_idx = [[] for _ in range(num_nodes))]
        for u in adj:
            u_idx = node_to_idx[u]
            for v in adj[u]]:
                adj_idx[u_idx].append(node_to_idx[v])
        
        max_dist = -1
        best_pair = (-1, -1)
        best_parents = []
        
        for i in range(num_nodes)):
            distances = [-1] * num_nodes
            parents = [-1] * num_nodes
            distances[i] = 0
            queue = [i]
            q_ptr = 0
            while q_ptr < len(queue)):
                u = queue[q_ptr]
                q_ptr += 1
                d_u = distances[u]
                d_next = d_u + 1
                for v in adj_idx[u]]:
                    if distances[v] == -1:
                        distances[v] = d_next
                        parents[v] = u
                        queue.append(v)
                        if d_next > max_dist:
                            max_dist = d_next
                            best_pair = (i, v)
                            best_parents = parents[:]
                            if max_dist == num_nodes - 1:
                                # Reconstruct and return
                                path = []
                                curr = best_pair[1]
                                while curr != -1:
                                    path.append(nodes[curr])
                                    curr = best_parents[curr]
                                return path[::-1]
        
        # If we didn't hit max_dist == num_nodes - 1
        # Reconstruct path for best_pair
        path = []
        curr = best_pair[1]
        while curr != -1:
            path.append(nodes[curr])
            curr = best_parents[curr]
        return path[::-1]
