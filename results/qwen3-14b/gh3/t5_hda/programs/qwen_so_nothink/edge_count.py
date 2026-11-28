def solve(adj, nodes, edge_list, params):
    return len(edge_list)

def make_params(rng, adj, nodes, edge_list):
    return {}

def check(adj, nodes, edge_list, params, answer):
    correct = len(edge_list)
    return (answer == correct, f"Expected {correct}, got {answer}")
