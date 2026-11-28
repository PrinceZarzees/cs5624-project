from collections import deque

    def solve(adj, nodes, edge_list, params):
        n = len(nodes)
        if n == 0: return []
        if n == 1: return [nodes[0]]]
        
        node_to_idx = {node: i for i, node in enumerate(nodes))}
        idx_to_node = {i: node for i, node in enumerate(nodes))}
        
        adj_idx = [[] for _ in range(n))]
        for u in adj:
            u_idx = node_to_idx[u]
            for v in adj[u]]:
                adj_idx[u_idx].append(node_to_idx[v]))
        
        if len(edge_list) == n - 1:
            # Tree case
            dist = [-1] * n
            dist[0] = 0
            queue = deque([0]))
            u = 0
            while queue:
                curr = queue.popleft()
                if dist[curr] > dist[u]:
                    u = curr
                for v in adj_idx[curr]]:
                    if dist[v] == -1:
                        dist[v] = dist[curr] + 1
                        queue.append(v))
            dist = [-1] * n
            dist[u] = 0
            parent = [-1] * n
            queue = deque([u]))
            v = u
            while queue:
                curr = queue.popleft()
                if dist[curr] > dist[v]:
                    v = curr
                for neighbor in adj_idx[curr]]:
                    if dist[neighbor] == -1:
                        dist[neighbor] = dist[curr] + 1
                        parent[neighbor] = curr
                        queue.append(neighbor))
            path = []
            curr = v
            while curr != -1:
                path.append(idx_to_node[curr]))
                curr = parent[curr])
             return path[::-1]
        else:
            # General graph
            global_max_dist = -1
            best_path = []
            dist = [0] * n
            visited = [0] * n
            parent = [-1] * n
            token = 0
            for start_idx in range(n)):
                token += 1
                dist[start_idx] = 0
                visited[start_idx] = token
                parent[start_idx] = -1
                queue = deque([start_idx]))
                farthest_node = start_idx
                while queue:
                    curr_node = queue.popleft()
                    if dist[curr_node] > dist[farthest_node]]:
                        farthest_node = curr_node
                    d_next = dist[curr_node] + 1
                    for neighbor in adj_idx[curr_node]]:
                        if visited[neighbor] != token:
                            visited[neighbor] = token
                            dist[neighbor] = d_next
                            parent[neighbor] = curr_node
                            queue.append(neighbor))
                if dist[farthest_node] > global_max_dist:
                    global_max_dist = dist[farthest_node]
                    path = []
                    curr = farthest_node
                    while curr != -1:
                        path.append(idx_to_node[curr]))
                        curr = parent[curr])
                    best_path = path[::-1]
             return best_path
