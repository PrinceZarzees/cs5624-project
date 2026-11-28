def solve(adj, nodes, edge_list, params):
        num_nodes = len(nodes)
        if num_nodes == 0:
            return []
        if num_nodes == 1:
            return [nodes[0]]] # NO!
