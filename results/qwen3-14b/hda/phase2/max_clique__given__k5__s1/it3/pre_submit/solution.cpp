// ---------------------------------------------------------------------------
// HDA graph-loading template (given verbatim to the Harness Developing Agent).
// Input format (stdin):
//   line 1 : n m directed weighted      (directed, weighted are 0/1)
//   next m : u v        (weighted == 0)   or   u v w   (weighted == 1)
//            nodes are 0 .. n-1, no self-loops, no duplicate edges
//            (for directed graphs u->v and v->u may both appear)
//   last   : k q1 q2 ... qk               (k = NUMBER of query arguments; not a type code)
// Output (stdout): exactly one line holding the answer.
// Rules: C++17, standard library only, no file I/O, no threads, single file.
// ---------------------------------------------------------------------------
#include <bits/stdc++.h>
using namespace std;

struct Edge { int u, v; long long w; };

struct Graph {
    int n = 0;
    long long m = 0;
    bool directed = false, weighted = false;
    vector<Edge> edges;          // edge list exactly as read
    int query_k = 0;             // number of query arguments (k on the last line)
    vector<long long> query;     // query arguments q1..qk (may be empty)
};

static Graph read_graph() {
    Graph g;
    int d = 0, w = 0;
    if (!(cin >> g.n >> g.m >> d >> w)) return g;
    g.directed = d; g.weighted = w;
    g.edges.resize(g.m);
    for (auto &e : g.edges) {
        cin >> e.u >> e.v;
        e.w = 1;
        if (g.weighted) cin >> e.w;
    }
    int k = 0;
    if (cin >> k) { g.query_k = k; g.query.resize(k); for (auto &q : g.query) cin >> q; }
    return g;
}

// Optional helper: adjacency lists (for undirected graphs each edge is added
// in both directions). Pair = (neighbor, weight).
static vector<vector<pair<int,long long>>> adjacency(const Graph &g) {
    vector<vector<pair<int,long long>>> adj(g.n);
    for (const auto &e : g.edges) {
        adj[e.u].push_back({e.v, e.w});
        if (!g.directed) adj[e.v].push_back({e.u, e.w});
    }
    return adj;
}

// Function to find maximum clique using backtracking with pruning
vector<int> findMaxClique(const vector<vector<int>>& adj) {
    vector<int> maxClique;
    vector<int> currentClique;
    
    // Sort nodes by degree in descending order for better pruning
    vector<int> nodes;
    for (int i = 0; i < adj.size(); ++i) {
        nodes.push_back(i);
    }
    sort(nodes.begin(), nodes.end(), [&](int a, int b) {
        return adj[a].size() > adj[b].size();
    });
    
    // Recursive backtracking function
    function<void(int)> backtrack = [&](int index) {
        // Check if current clique is better than the best found so far
        if (currentClique.size() > maxClique.size()) {
            maxClique = currentClique;
        }
        
        // Prune if we can't improve on the best clique
        if (currentClique.size() + (nodes.size() - index) <= maxClique.size()) {
            return;
        }
        
        // Try adding each node
        for (int i = index; i < nodes.size(); ++i) {
            int node = nodes[i];
            bool canAdd = true;
            
            // Check if node is connected to all nodes in current clique
            for (int member : currentClique) {
                if (find(adj[member].begin(), adj[member].end(), node) == adj[member].end()) {
                    canAdd = false;
                    break;
                }
            }
            
            if (canAdd) {
                currentClique.push_back(node);
                backtrack(i + 1);
                currentClique.pop_back();
            }
        }
    };
    
    backtrack(0);
    return maxClique;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    Graph g = read_graph();
    auto adj = adjacency(g);
    
    // Convert adjacency list to list of neighbors (without weights)
    vector<vector<int>> neighbors(g.n);
    for (int u = 0; u < g.n; ++u) {
        for (const auto& pair : adj[u]) {
            neighbors[u].push_back(pair.first);
        }
    }
    
    // Find maximum clique
    vector<int> maxClique = findMaxClique(neighbors);
    
    // Output the result
    cout << "[";
    for (size_t i = 0; i < maxClique.size(); ++i) {
        cout << maxClique[i];
        if (i != maxClique.size() - 1) {
            cout << ", ";
        }
    }
    cout << "]\n";
    
    return 0;
}
