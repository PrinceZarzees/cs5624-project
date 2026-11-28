def solve(adj, nodes, edge_list, params):
            num_nodes = len(nodes)
            if num_nodes == 0: return []
            if num_nodes == 1: return [nodes[0]]
            
            node_to_idx = {node: i for i, node in enumerate(nodes)}
            adj_idx = [[] for _ in range(num_nodes)]
            for u in adj:
                u_idx = node_to_idx[u]
                for v in adj[u]]:
                    adj_idx[u_idx].append(node_to_idx[v])
            
            max_dist = -1
            best_pair = (0, 0)
            dist = [-1] * num_nodes
            visited_time = [-1] * num_nodes
            
            for i in range(num_nodes):
                dist[i] = 0
                visited_time[i] = i + 1
                queue = [i]
                q_ptr = 0
                while q_ptr < len(queue):
                    u = queue[q_ptr]
                    q_ptr += 1
                    d_u_plus_1 = dist[u] + 1
                    for v in adj_idx[u]]:
                        if visited_time[v] != i + 1:
                            visited_time[v] = i + 1
                            dist[v] = d_u_plus_1
                            queue.append(v)
                            if d_u_plus_1 > max_dist:
                                max_dist = d_u_plus_1
                                best_pair = (i, v)
                                
            # Re-run BFS for best_pair to get the path
            start_node, end_node = best_pair
            # ... (same BFS as before)
