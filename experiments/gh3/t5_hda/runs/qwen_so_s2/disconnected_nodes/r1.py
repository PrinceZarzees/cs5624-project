from collections import deque

def solve(adj, nodes, edge_list, params):
    node = params['node']
    if node not in adj:
        return []
    reachable = set()
    queue = deque([node])
    reachable.add(node)
    while queue:
        current = queue.popleft()
        for neighbor in adj[current]:
            if neighbor not in reachable:
                reachable.add(neighbor)
                queue.append(neighbor)
    answer = [n for n in nodes if n not in reachable and n != node]
    answer.sort()
    return answer

def make_params(rng, adj, nodes, edge_list):
    if not nodes:
        return None
    node = rng.choice(nodes)
    return {'node': node}

def check(adj, nodes, edge_list, params, answer):
    node = params['node']
    reachable = set()
    queue = deque([node])
    reachable.add(node)
    while queue:
        current = queue.popleft()
        for neighbor in adj[current]:
            if neighbor not in reachable:
                reachable.add(neighbor)
                queue.append(neighbor)
    correct = [n for n in nodes if n not in reachable and n != node]
    correct.sort()
    ok = answer == correct
    return (ok, f"expected {correct}, got {answer}" if not ok else "correct")
