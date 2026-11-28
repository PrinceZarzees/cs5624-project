def solve(adj, nodes, edge_list, params):
        visited = set()
        result = []
        for node in nodes:
            if node not in visited:
                result.append(node)
                stack = [node]
                visited.add(node)
                while stack:
                    u = stack.pop()
                    neighbors = adj.get(u, [])
                    for v in neighbors:
                        if v not in visited:
                            visited.add(v)
                            stack.append(v)
        return result

    def make_params(rng, adj, nodes, edge_list):
        return {}

    def check(adj, nodes, edge_list, params, answer):
        visited = set()
        components = []
        for node in nodes:
            if node not in visited:
                component = []
                stack = [node]
                visited.add(node)
                while stack:
                    u = stack.pop()
                    component.append(u)
                    for v in adj.get(u, []):
                        if v not in visited:
                            visited.add(v)
                            stack.append(v)
                components.append(set(component))
        
        if len(answer) != len(components):
            return False, "Wrong number of components"
        
        node_to_comp = {}
        for i, comp in enumerate(components):
            for node in comp:
                node_to_comp[node] = i
        
        comp_ids_in_answer = set()
        for node in answer:
            if node not in node_to_comp:
                return False, "Node in answer not in graph"
            cid = node_to_comp[node]
            if cid in comp_ids_in_answer:
                return False, "Two nodes in answer belong to the same component"
            comp_ids_in_answer.add(cid)
            
        if len(comp_ids_in_answer) != len(components):
            return False, "Not all components are represented"
            
        return True, ""
