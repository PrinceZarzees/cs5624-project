def solve(adj, nodes, edge_list, params):
    visited = set()
    for node in nodes:
        if node not in visited:
            stack = [(node, None, False)]
            current_path = set()
            parent_map = {}
            while stack:
                current, parent, is_processed = stack.pop()
                if is_processed:
                    current_path.remove(current)
                    continue
                if current in visited:
                    continue
                visited.add(current)
                current_path.add(current)
                parent_map[current] = parent
                stack.append((current, parent, True))
                for neighbor in adj[current]:
                    if neighbor == parent:
                        continue
                    if neighbor in current_path:
                        cycle = [current]
                        temp = current
                        while temp != neighbor:
                            temp = parent_map[temp]
                            cycle.append(temp)
                        cycle.reverse()
                        return cycle
                    else:
                        stack.append((neighbor, current, False))
    return []
